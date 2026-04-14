#!/usr/bin/env python3
"""
pull_connections.py
-------------------
Daily script: fetches fresh curated posts from LinkedIn, X (Twitter), and
Reddit and writes them into Firestore at:

  curated_posts/{platform}/{post_id}

Run directly:
  cd /Users/michaelsherman/cc-voice-comments/backend
  source .venv/bin/activate
  python -m scripts.pull_connections

Or via the /run-daily workflow.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

# ---------------------------------------------------------------------------
# Allow running as `python -m scripts.pull_connections` from backend/
# ---------------------------------------------------------------------------
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import httpx
from dotenv import load_dotenv  # type: ignore[import-untyped]

load_dotenv(Path(__file__).resolve().parents[1] / ".env")

from google.cloud import firestore  # noqa: E402

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [pull_connections] %(levelname)s %(message)s",
    datefmt="%Y-%m-%dT%H:%M:%S",
)
log = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Firestore helpers
# ---------------------------------------------------------------------------
GOOGLE_CLOUD_PROJECT = os.getenv("GOOGLE_CLOUD_PROJECT")
FIRESTORE_DATABASE = os.getenv("FIRESTORE_DATABASE", "")


def get_db() -> firestore.AsyncClient:
    if FIRESTORE_DATABASE and FIRESTORE_DATABASE not in {"(default)", "default"}:
        return firestore.AsyncClient(
            project=GOOGLE_CLOUD_PROJECT, database=FIRESTORE_DATABASE
        )
    return firestore.AsyncClient(project=GOOGLE_CLOUD_PROJECT)


def post_doc(
    db: firestore.AsyncClient, platform: str, post_id: str
) -> firestore.AsyncDocumentReference:
    return (
        db.collection("curated_posts").document(platform).collection("posts").document(post_id)
    )


def stable_id(content: str) -> str:
    """Deterministic short ID so re-runs don't duplicate posts."""
    return hashlib.sha1(content.encode()).hexdigest()[:16]


# ---------------------------------------------------------------------------
# Platform fetchers
# ---------------------------------------------------------------------------

REDDIT_SUBREDDITS = [
    "ExperiencedDevs",
    "cscareerquestions",
    "MachineLearning",
    "startups",
    "freelance",
]


async def fetch_reddit(client: httpx.AsyncClient) -> list[dict[str, Any]]:
    posts: list[dict[str, Any]] = []
    headers = {"User-Agent": "cc-voice-comments/1.0 (daily-pull)"}
    for sub in REDDIT_SUBREDDITS:
        url = f"https://www.reddit.com/r/{sub}/hot.json?limit=5"
        try:
            resp = await client.get(url, headers=headers, timeout=15)
            resp.raise_for_status()
            data = resp.json()
            for child in data.get("data", {}).get("children", []):
                d = child.get("data", {})
                body = (d.get("selftext") or d.get("title") or "").strip()
                if not body or d.get("stickied"):
                    continue
                content = f"{d.get('title', '')}\n\n{body}".strip()
                posts.append(
                    {
                        "platform": "reddit",
                        "subreddit": sub,
                        "postId": d.get("id", stable_id(content)),
                        "title": d.get("title", ""),
                        "content": content,
                        "author": d.get("author", ""),
                        "url": f"https://reddit.com{d.get('permalink', '')}",
                        "score": d.get("score", 0),
                        "pulledAt": datetime.now(timezone.utc),
                    }
                )
        except Exception as exc:  # noqa: BLE001
            log.warning("Reddit r/%s fetch failed: %s", sub, exc)
    return posts


async def fetch_hacker_news(client: httpx.AsyncClient) -> list[dict[str, Any]]:
    """HN Ask / Show / Job posts (public API, no auth)."""
    posts: list[dict[str, Any]] = []
    try:
        resp = await client.get(
            "https://hacker-news.firebaseio.com/v0/beststories.json", timeout=10
        )
        resp.raise_for_status()
        story_ids: list[int] = resp.json()[:20]
    except Exception as exc:  # noqa: BLE001
        log.warning("HN top-story list failed: %s", exc)
        return posts

    for sid in story_ids:
        try:
            r = await client.get(
                f"https://hacker-news.firebaseio.com/v0/item/{sid}.json", timeout=10
            )
            r.raise_for_status()
            d = r.json() or {}
            title = d.get("title", "")
            text = d.get("text", "")
            content = f"{title}\n\n{text}".strip()
            if not content:
                continue
            posts.append(
                {
                    "platform": "hackernews",
                    "postId": str(sid),
                    "title": title,
                    "content": content,
                    "author": d.get("by", ""),
                    "url": d.get("url") or f"https://news.ycombinator.com/item?id={sid}",
                    "score": d.get("score", 0),
                    "pulledAt": datetime.now(timezone.utc),
                }
            )
        except Exception as exc:  # noqa: BLE001
            log.debug("HN story %s failed: %s", sid, exc)
    return posts


def _mock_linkedin_posts() -> list[dict[str, Any]]:
    """
    LinkedIn requires OAuth. These are realistic seed posts used until
    you wire up a LinkedIn OAuth token via LINKEDIN_ACCESS_TOKEN in .env.
    """
    return [
        {
            "platform": "linkedin",
            "postId": stable_id("linkedin-seed-1"),
            "content": (
                "The best engineers I've worked with don't just write code — "
                "they ask 'why are we building this?' before writing a single line. "
                "Curiosity is a superpower."
            ),
            "author": "Seed Post (LinkedIn OAuth not configured)",
            "url": "",
            "pulledAt": datetime.now(timezone.utc),
        },
        {
            "platform": "linkedin",
            "postId": stable_id("linkedin-seed-2"),
            "content": (
                "Remote work taught me that documentation > meetings. "
                "If your team can't operate from a doc, your process isn't scalable."
            ),
            "author": "Seed Post (LinkedIn OAuth not configured)",
            "url": "",
            "pulledAt": datetime.now(timezone.utc),
        },
    ]


async def fetch_linkedin(_client: httpx.AsyncClient) -> list[dict[str, Any]]:
    token = os.getenv("LINKEDIN_ACCESS_TOKEN")
    if not token:
        log.info(
            "LINKEDIN_ACCESS_TOKEN not set — using seed posts. "
            "Add token to backend/.env to enable live LinkedIn pulls."
        )
        return _mock_linkedin_posts()

    # Real LinkedIn UGC Posts API (requires r_liteprofile + w_member_social scope)
    headers = {
        "Authorization": f"Bearer {token}",
        "X-Restli-Protocol-Version": "2.0.0",
    }
    try:
        resp = await _client.get(
            "https://api.linkedin.com/v2/ugcPosts?q=authors&count=10",
            headers=headers,
            timeout=15,
        )
        resp.raise_for_status()
        data = resp.json()
        posts = []
        for item in data.get("elements", []):
            specific = item.get("specificContent", {}).get(
                "com.linkedin.ugc.ShareContent", {}
            )
            text = (
                specific.get("shareCommentary", {}).get("text", "")
                or specific.get("shareMediaCategory", "")
            )
            post_id = item.get("id", stable_id(text))
            posts.append(
                {
                    "platform": "linkedin",
                    "postId": post_id,
                    "content": text,
                    "author": item.get("author", ""),
                    "url": f"https://www.linkedin.com/feed/update/{post_id}",
                    "pulledAt": datetime.now(timezone.utc),
                }
            )
        return posts
    except Exception as exc:  # noqa: BLE001
        log.warning("LinkedIn fetch failed: %s", exc)
        return _mock_linkedin_posts()


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

async def run() -> dict[str, int]:
    if not GOOGLE_CLOUD_PROJECT:
        log.error(
            "GOOGLE_CLOUD_PROJECT is not set. "
            "Add it to backend/.env and run: gcloud auth application-default login"
        )
        sys.exit(1)

    db = get_db()
    stats: dict[str, int] = {}

    async with httpx.AsyncClient() as client:
        fetchers = {
            "reddit": fetch_reddit(client),
            "hackernews": fetch_hacker_news(client),
            "linkedin": fetch_linkedin(client),
        }

        results = await asyncio.gather(*fetchers.values(), return_exceptions=True)

        for platform, result in zip(fetchers.keys(), results):
            if isinstance(result, Exception):
                log.error("[%s] Fetch raised exception: %s", platform, result)
                stats[platform] = 0
                continue

            posts: list[dict[str, Any]] = result  # type: ignore[assignment]
            written = 0
            for post in posts:
                pid = post.get("postId") or stable_id(post.get("content", ""))
                try:
                    await post_doc(db, platform, pid).set(post, merge=True)
                    written += 1
                except Exception as exc:  # noqa: BLE001
                    log.warning("[%s] Failed to write post %s: %s", platform, pid, exc)

            log.info("[%s] wrote %d/%d posts", platform, written, len(posts))
            stats[platform] = written

    log.info("Done. Summary: %s", json.dumps(stats))
    return stats


if __name__ == "__main__":
    asyncio.run(run())
