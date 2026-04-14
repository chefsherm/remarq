from __future__ import annotations

import httpx


async def transcribe_audio(*, audio_bytes: bytes, api_key: str) -> str:
    async with httpx.AsyncClient(timeout=60) as client:
        response = await client.post(
            "https://api.elevenlabs.io/v1/speech-to-text",
            headers={"xi-api-key": api_key},
            files={"file": ("audio.webm", audio_bytes, "audio/webm")},
            data={"model_id": "scribe_v1"},
        )
        response.raise_for_status()
        result = response.json()
        text = result.get("text", "")
        return text if isinstance(text, str) else ""

