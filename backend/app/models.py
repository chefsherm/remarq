from __future__ import annotations

from pydantic import BaseModel, Field


class VoiceTextIngestRequest(BaseModel):
    uid: str = Field(..., min_length=1)
    text: str = Field(..., min_length=1)
    source: str = Field(default="paste")


class CommentRequest(BaseModel):
    uid: str = Field(..., min_length=1)
    voice_corpus: str = Field(..., min_length=1)
    post_content: str = Field(..., min_length=1)
    platform: str = Field(..., pattern="^(linkedin|x|reddit)$")


class ScheduleCommentRequest(BaseModel):
    uid: str = Field(..., min_length=1)
    platform: str = Field(..., pattern="^(linkedin|x|reddit)$")
    postId: str = Field(..., min_length=1)
    postContent: str = Field(..., min_length=1)
    generatedComment: str = Field(..., min_length=1)
    scheduledFor: str | None = None

