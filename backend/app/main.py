from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import AsyncIterator

from anthropic import AsyncAnthropic
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse

from .elevenlabs import transcribe_audio
from .firestore import comment_history_doc, scheduled_comment_doc, upsert_voice_profile, voice_profile_doc
from .models import CommentRequest, ScheduleCommentRequest, VoiceTextIngestRequest
from .parsers import parse_upload_bytes
from .settings import settings
from .voice_prompt import VOICE_SYSTEM_PROMPT


app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    # For browser fetch(), CORS must NOT be "*" when credentials are allowed.
    # Default to localhost dev origins; override via CORS_ORIGINS env (comma-separated).
    allow_origins=(
        [o.strip() for o in settings.cors_origins.split(",") if o.strip()]
        if settings.cors_origins.strip() and settings.cors_origins.strip() != "*"
        else ["http://localhost:3000", "http://127.0.0.1:3000"]
    ),
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/healthz")
async def healthz():
    return {"ok": True}


@app.post("/api/voice-profile/text")
async def ingest_text(payload: VoiceTextIngestRequest):
    corpus = payload.text.strip()
    if not corpus:
        raise HTTPException(status_code=400, detail="Empty text")
    try:
        saved = await upsert_voice_profile(
            uid=payload.uid,
            corpus=corpus,
            source=payload.source or "paste",
            char_count=len(corpus),
        )
        return saved
    except Exception as e:  # noqa: BLE001
        raise HTTPException(
            status_code=500,
            detail=(
                "Failed to write voice profile to Firestore. "
                "Common fixes: (1) set GOOGLE_CLOUD_PROJECT in backend/.env, "
                "(2) run `gcloud auth application-default login`, "
                "(3) leave FIRESTORE_DATABASE empty unless you created a non-default Firestore database id. "
                f"Raw error: {type(e).__name__}: {e}"
            ),
        ) from e


@app.post("/api/voice-profile/upload")
async def ingest_upload(uid: str, file: UploadFile = File(...)):
    blob = await file.read()
    if not blob:
        raise HTTPException(status_code=400, detail="Empty file")
    try:
        corpus = parse_upload_bytes(file.filename or "upload", blob).strip()
    except Exception as e:  # noqa: BLE001
        raise HTTPException(status_code=400, detail=str(e)) from e
    if not corpus:
        raise HTTPException(status_code=400, detail="Could not extract any user text")
    try:
        saved = await upsert_voice_profile(
            uid=uid,
            corpus=corpus,
            source="upload",
            char_count=len(corpus),
        )
        return saved
    except Exception as e:  # noqa: BLE001
        raise HTTPException(
            status_code=500,
            detail=(
                "Failed to write voice profile to Firestore. "
                "Common fixes: (1) set GOOGLE_CLOUD_PROJECT in backend/.env, "
                "(2) run `gcloud auth application-default login`, "
                "(3) leave FIRESTORE_DATABASE empty unless you created a non-default Firestore database id. "
                f"Raw error: {type(e).__name__}: {e}"
            ),
        ) from e


@app.post("/api/voice-profile/audio")
async def ingest_audio(uid: str, file: UploadFile = File(...)):
    if not settings.elevenlabs_api_key:
        raise HTTPException(status_code=500, detail="ELEVENLABS_API_KEY not configured")
    audio = await file.read()
    if not audio:
        raise HTTPException(status_code=400, detail="Empty audio")
    transcript = (await transcribe_audio(audio_bytes=audio, api_key=settings.elevenlabs_api_key)).strip()
    if not transcript:
        raise HTTPException(status_code=400, detail="Transcription empty")
    saved = await upsert_voice_profile(
        uid=uid,
        corpus=transcript,
        source="audio",
        char_count=len(transcript),
    )
    return saved


@app.get("/api/voice-profile/{uid}")
async def get_voice_profile(uid: str):
    ref = voice_profile_doc(uid)
    snap = await ref.get()
    if not snap.exists:
        raise HTTPException(status_code=404, detail="Voice profile not found")
    return snap.to_dict() or {}


def _sse(data: str) -> str:
    safe = data.replace("\r", "")
    return f"data: {safe}\n\n"


@app.post("/api/generate-comment")
async def generate_comment(payload: CommentRequest):
    if not settings.anthropic_api_key:
        raise HTTPException(status_code=500, detail="ANTHROPIC_API_KEY not configured")

    client = AsyncAnthropic(api_key=settings.anthropic_api_key)

    async def stream() -> AsyncIterator[str]:
        async with client.messages.stream(
            model="claude-sonnet-4-20250514",
            max_tokens=500,
            system=VOICE_SYSTEM_PROMPT,
            messages=[
                {
                    "role": "user",
                    "content": (
                        "My writing samples:\n---\n"
                        f"{payload.voice_corpus}\n"
                        "---\n\n"
                        "Post to comment on:\n"
                        f"\"{payload.post_content}\"\n\n"
                        f"Platform: {payload.platform}"
                    ),
                }
            ],
        ) as s:
            async for text in s.text_stream:
                if text:
                    yield _sse(text)

        yield _sse("[[DONE]]")

    async def stream_and_persist() -> AsyncIterator[str]:
        chunks: list[str] = []
        async for event in stream():
            if event.startswith("data: ") and event.strip() != "data: [[DONE]]":
                chunks.append(event[len("data: ") :].rstrip("\n"))
            yield event

        comment = "".join(chunks).strip()
        if comment:
            comment_id = uuid.uuid4().hex
            now = datetime.now(timezone.utc)
            await comment_history_doc(payload.uid, comment_id).set(
                {
                    "platform": payload.platform,
                    "generatedComment": comment,
                    "posted": False,
                    "createdAt": now,
                }
            )

    return StreamingResponse(stream_and_persist(), media_type="text/event-stream")


@app.post("/api/comments/schedule")
async def schedule_comment(payload: ScheduleCommentRequest):
    comment_id = uuid.uuid4().hex
    now = datetime.now(timezone.utc)
    scheduled_for = payload.scheduledFor
    try:
        scheduled_ts = (
            datetime.fromisoformat(scheduled_for).astimezone(timezone.utc)
            if scheduled_for
            else now
        )
    except Exception:  # noqa: BLE001
        scheduled_ts = now

    await scheduled_comment_doc(payload.uid, comment_id).set(
        {
            "platform": payload.platform,
            "postId": payload.postId,
            "postContent": payload.postContent,
            "generatedComment": payload.generatedComment,
            "status": "pending",
            "scheduledFor": scheduled_ts,
            "postedAt": None,
            "twilioNotified": False,
        }
    )
    return {"commentId": comment_id, "status": "pending"}


# OAuth callbacks (stubs)
@app.post("/api/auth/linkedin")
async def auth_linkedin():
    raise HTTPException(status_code=501, detail="Not implemented (MVP: no OAuth yet)")


@app.post("/api/auth/x")
async def auth_x():
    raise HTTPException(status_code=501, detail="Not implemented (MVP: no OAuth yet)")


@app.post("/api/auth/reddit")
async def auth_reddit():
    raise HTTPException(status_code=501, detail="Not implemented (MVP: no OAuth yet)")

