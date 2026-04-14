from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from google.cloud import firestore

from .settings import settings


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def get_db() -> firestore.AsyncClient:
    project = settings.google_cloud_project
    database = settings.firestore_database
    # Most projects use the default Firestore database. Only pass a database id
    # when you *explicitly* use a non-default multi-database setup.
    if database and database not in {"(default)", "default"}:
        return firestore.AsyncClient(project=project, database=database)
    return firestore.AsyncClient(project=project)


def voice_profile_doc(uid: str) -> firestore.AsyncDocumentReference:
    db = get_db()
    return db.collection("users").document(uid).collection("voiceProfile").document(
        "current"
    )


def scheduled_comment_doc(uid: str, comment_id: str) -> firestore.AsyncDocumentReference:
    db = get_db()
    return (
        db.collection("users")
        .document(uid)
        .collection("scheduledComments")
        .document(comment_id)
    )


def comment_history_doc(uid: str, comment_id: str) -> firestore.AsyncDocumentReference:
    db = get_db()
    return (
        db.collection("users")
        .document(uid)
        .collection("commentHistory")
        .document(comment_id)
    )


async def upsert_voice_profile(
    *,
    uid: str,
    corpus: str,
    source: str,
    char_count: int,
) -> dict[str, Any]:
    ref = voice_profile_doc(uid)
    snap = await ref.get()
    now = utcnow()
    created_at = now
    if snap.exists:
        existing = snap.to_dict() or {}
        created_at = existing.get("createdAt", created_at)
    payload = {
        "corpus": corpus,
        "source": source,
        "charCount": char_count,
        "createdAt": created_at,
        "updatedAt": now,
    }
    await ref.set(payload)
    return payload

