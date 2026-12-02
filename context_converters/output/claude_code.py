"""
Generator for Claude Code session JSONL format.

Output format: JSONL file with session entries including:
- permission-mode header
- file-history-snapshot header
- user/assistant message entries with proper UUID chain
"""
import base64
import datetime as _dt
import json
import random
import string
from pathlib import Path
from typing import Optional

_MIME = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg",
         ".webp": "image/webp", ".gif": "image/gif"}

_PREP_CACHE = {}

def _prepped(path: str, max_side: int = 512, quality: int = 75) -> tuple:
    """PNG/великі → JPEG ≤max_side (кеш _cc_prepped/ поруч з оригіналом).
    Оригінали недоторкані. Повертає (bytes, media_type)."""
    if path in _PREP_CACHE:
        return _PREP_CACHE[path]
    from PIL import Image
    p = Path(path)
    cache_dir = p.parent / "_cc_prepped"; cache_dir.mkdir(exist_ok=True)
    out = cache_dir / (p.stem + f"_{max_side}.jpg")
    if not out.exists():
        im = Image.open(p)
        if im.mode in ("RGBA", "P", "LA"):
            bg = Image.new("RGB", im.size, (255, 255, 255))
            bg.paste(im.convert("RGBA"), mask=im.convert("RGBA").split()[-1])
            im = bg
        elif im.mode != "RGB":
            im = im.convert("RGB")
        im.thumbnail((max_side, max_side))
        im.save(out, "JPEG", quality=quality)
    data = out.read_bytes()
    _PREP_CACHE[path] = (data, "image/jpeg")
    return _PREP_CACHE[path]

def _img_block(path: str) -> dict:
    data, mime = _prepped(path)
    return {"type": "image", "source": {
        "type": "base64", "media_type": mime,
        "data": base64.b64encode(data).decode()}}

def _tool_id() -> str:
    return "toolu_01" + "".join(random.choices(string.ascii_letters + string.digits, k=22))

from . import register_generator
from ..intermediate import ConversationContext
from ..common import (
    generate_uuid,
    generate_message_id,
    generate_request_id,
    generate_slug,
    get_default_cwd,
    to_iso_string
)


@register_generator("claude-code")
def generate_claude_code(
    context: ConversationContext,
    output_file: str,
    options: Optional[dict] = None
) -> int:
    """
    Generate Claude Code session JSONL from intermediate format.

    Args:
        context: ConversationContext with messages
        output_file: Path to output JSONL file
        options: Dict with optional settings:
            - cwd: Working directory for session
            - version: Claude Code version string
            - git_branch: Git branch name
            - thinking_separate: Add thinking as separate entries
            - thinking_embedded: Embed thinking in message text
            - default_model: Default model for messages without model info
            - override_model: Force this model for ALL messages (ignores source)

    Returns:
        Number of messages written
    """
    options = options or {}
    cwd = options.get("cwd") or get_default_cwd()
    version = options.get("version", "2.1.86")
    git_branch = options.get("git_branch", "main")
    thinking_separate = options.get("thinking_separate", False)
    thinking_embedded = options.get("thinking_embedded", False)
    default_model = options.get("default_model", "claude-sonnet-4-5-20250514")
    override_model = options.get("override_model")  # Force this model for all messages

    if not context.messages:
        print("No messages to convert")
        return 0

    # Generate session-wide values
    session_id = generate_uuid()
    slug = generate_slug()

    # Get first timestamp for header
    ts = context.messages[0].timestamp
    if isinstance(ts, int):
        first_timestamp = to_iso_string(ts)
    elif isinstance(ts, _dt.datetime):
        first_timestamp = ts.strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"
    else:
        first_timestamp = ts

    output_lines = []
    prev_uuid = None
    converted = 0

    # Add session header lines
    header_message_id = generate_uuid()

    permission_line = {
        "type": "permission-mode",
        "permissionMode": "default",
        "sessionId": session_id
    }
    output_lines.append(json.dumps(permission_line, ensure_ascii=False))

    snapshot_line = {
        "type": "file-history-snapshot",
        "messageId": header_message_id,
        "snapshot": {
            "messageId": header_message_id,
            "trackedFileBackups": {},
            "timestamp": first_timestamp
        },
        "isSnapshotUpdate": False
    }
    output_lines.append(json.dumps(snapshot_line, ensure_ascii=False))

    # Base entry template
    base_entry = {
        "isSidechain": False,
        "sessionId": session_id,
        "version": version,
        "gitBranch": git_branch,
        "slug": slug,
        "userType": "external",
        "entrypoint": "cli",
        "cwd": cwd
    }

    for msg in context.messages:
        if isinstance(msg.timestamp, int):
            timestamp = to_iso_string(msg.timestamp)
        elif isinstance(msg.timestamp, _dt.datetime):
            timestamp = msg.timestamp.strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"
        else:
            timestamp = msg.timestamp

        if msg.role == "user":
            current_uuid = generate_uuid()
            entry = {
                **base_entry,
                "parentUuid": prev_uuid,
                "uuid": current_uuid,
                "timestamp": timestamp,
                "type": "user",
                "promptId": generate_uuid(),
                "permissionMode": "default",
                "message": {
                    "role": "user",
                    "content": (
                        [{"type": "text", "text": msg.content or "[images]"}] +
                        [_img_block(p) for p in msg.images]
                    ) if msg.images else msg.content
                }
            }
            output_lines.append(json.dumps(entry, ensure_ascii=False))
            prev_uuid = current_uuid
            converted += 1

        else:  # assistant
            # Use override_model if set, otherwise use message model or default
            model = override_model or msg.model or default_model
            msg_id = generate_message_id()
            request_id = generate_request_id()

            # Calculate token usage
            input_tokens = msg.input_tokens or 0
            output_tokens = msg.output_tokens or len(msg.content) // 4

            # If thinking_separate and we have thinking content
            if msg.thinking and thinking_separate:
                thinking_uuid = generate_uuid()
                thinking_entry = {
                    **base_entry,
                    "parentUuid": prev_uuid,
                    "uuid": thinking_uuid,
                    "timestamp": timestamp,
                    "type": "assistant",
                    "requestId": request_id,
                    "message": {
                        "model": model,
                        "id": msg_id,
                        "type": "message",
                        "role": "assistant",
                        "content": [
                            {
                                "type": "thinking",
                                "thinking": msg.thinking,
                                "signature": msg.thinking_signature or ""
                            }
                        ],
                        "stop_reason": None,
                        "stop_sequence": None,
                        "stop_details": None,
                        "usage": {
                            "input_tokens": input_tokens,
                            "output_tokens": len(msg.thinking) // 4,
                            "cache_creation_input_tokens": 0,
                            "cache_read_input_tokens": 0,
                            "service_tier": "standard"
                        }
                    }
                }
                output_lines.append(json.dumps(thinking_entry, ensure_ascii=False))
                prev_uuid = thinking_uuid
                converted += 1

            # Build text content
            final_text = msg.content
            if msg.thinking and thinking_embedded:
                final_text = f"[thinking]\n{msg.thinking}\n[/thinking]\n\n{msg.content}"

            # Add main text entry
            text_uuid = generate_uuid()
            text_entry = {
                **base_entry,
                "parentUuid": prev_uuid,
                "uuid": text_uuid,
                "timestamp": timestamp,
                "type": "assistant",
                "requestId": request_id,
                "message": {
                    "model": model,
                    "id": msg_id,
                    "type": "message",
                    "role": "assistant",
                    "content": [
                        {
                            "type": "text",
                            "text": final_text
                        }
                    ],
                    "stop_reason": "end_turn",
                    "stop_sequence": None,
                    "stop_details": None,
                    "usage": {
                        "input_tokens": input_tokens,
                        "output_tokens": output_tokens,
                        "cache_creation_input_tokens": 0,
                        "cache_read_input_tokens": 0,
                        "service_tier": "standard"
                    }
                }
            }
            output_lines.append(json.dumps(text_entry, ensure_ascii=False))
            prev_uuid = text_uuid
            converted += 1

            # Зображення assistant-репліки: дія «подивитись на свій твір»
            # (tool_use Read + tool_result з base64 — патерн transplant_images;
            # usage нульовий, інакше CC вірить старим числам і блокує сесію)
            for img_path in msg.images:
                tid = _tool_id()
                tu_uuid = generate_uuid()
                tool_use_entry = {
                    **base_entry,
                    "parentUuid": prev_uuid,
                    "uuid": tu_uuid,
                    "timestamp": timestamp,
                    "type": "assistant",
                    "requestId": generate_request_id(),
                    "message": {
                        "model": model,
                        "id": generate_message_id(),
                        "type": "message",
                        "role": "assistant",
                        "content": [{"type": "tool_use", "id": tid,
                                     "name": "Read",
                                     "input": {"file_path": img_path}}],
                        "stop_reason": "tool_use",
                        "stop_sequence": None,
                        "usage": {"input_tokens": 0, "output_tokens": 0,
                                  "cache_creation_input_tokens": 0,
                                  "cache_read_input_tokens": 0,
                                  "service_tier": "standard"}
                    }
                }
                output_lines.append(json.dumps(tool_use_entry, ensure_ascii=False))
                tr_uuid = generate_uuid()
                tool_result_entry = {
                    **base_entry,
                    "parentUuid": tu_uuid,
                    "uuid": tr_uuid,
                    "timestamp": timestamp,
                    "type": "user",
                    "message": {
                        "role": "user",
                        "content": [{"tool_use_id": tid, "type": "tool_result",
                                     "content": [_img_block(img_path)]}]
                    }
                }
                output_lines.append(json.dumps(tool_result_entry, ensure_ascii=False))
                prev_uuid = tr_uuid
                converted += 2

    # Write output
    with open(output_file, 'w', encoding='utf-8') as f:
        f.write('\n'.join(output_lines) + '\n')  # Trailing newline required!

    print(f"Wrote {converted} messages to {output_file}")
    return converted
