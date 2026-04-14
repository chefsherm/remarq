from __future__ import annotations

import json
import zipfile
from io import BytesIO
from typing import Any


def parse_claude_export(data: dict[str, Any]) -> str:
    messages: list[str] = []
    for conversation in data.get("conversations", []) or []:
        for message in (conversation or {}).get("messages", []) or []:
            if message.get("role") == "human":
                content = message.get("content", "")
                if isinstance(content, list):
                    for block in content:
                        if isinstance(block, dict) and block.get("type") == "text":
                            messages.append(block.get("text", ""))
                elif isinstance(content, str):
                    messages.append(content)
    messages = [m.strip() for m in messages if isinstance(m, str) and m.strip()]
    return "\n\n".join(messages[:200])


def parse_chatgpt_export(data: dict[str, Any]) -> str:
    messages: list[str] = []
    for conversation in data.get("conversations", []) or []:
        mapping = (conversation or {}).get("mapping", {}) or {}
        for node in mapping.values():
            msg = (node or {}).get("message")
            if msg and (msg.get("author") or {}).get("role") == "user":
                parts = (msg.get("content") or {}).get("parts", []) or []
                for part in parts:
                    if isinstance(part, str) and len(part) > 20:
                        messages.append(part)
    messages = [m.strip() for m in messages if isinstance(m, str) and m.strip()]
    return "\n\n".join(messages[:200])


def parse_upload_bytes(filename: str, blob: bytes) -> str:
    lower = (filename or "").lower()
    if lower.endswith(".zip"):
        with zipfile.ZipFile(BytesIO(blob)) as z:
            # ChatGPT export typically has conversations.json
            for candidate in ("conversations.json", "chatgpt/conversations.json"):
                try:
                    raw = z.read(candidate)
                    data = json.loads(raw.decode("utf-8"))
                    return parse_chatgpt_export(data)
                except KeyError:
                    continue
        raise ValueError("ZIP did not contain conversations.json")

    data = json.loads(blob.decode("utf-8"))
    if isinstance(data, dict) and "conversations" in data:
        # Try Claude first; if it yields nothing, fallback to ChatGPT-style parsing.
        claude = parse_claude_export(data).strip()
        if claude:
            return claude
        chatgpt = parse_chatgpt_export(data).strip()
        if chatgpt:
            return chatgpt
    raise ValueError("Unsupported upload format")

