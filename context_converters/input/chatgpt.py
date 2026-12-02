"""
Parser for the official ChatGPT data export (conversations.json).

Export structure (chat.openai.com / chatgpt.com -> Settings -> Data controls
-> Export data -> you receive a .zip with conversations.json at its root):

    [                                   # list of conversations
      {
        "title": "...",
        "create_time": 1700000000.0,
        "mapping": {                    # a TREE of nodes (edits create branches)
            "<node_id>": {
                "id": "<node_id>",
                "message": {...} | null,
                "parent": "<node_id>" | null,
                "children": ["<node_id>", ...]
            }, ...
        },
        "current_node": "<node_id>",    # tip of the branch the user last saw
        ...
      }, ...
    ]

We linearize ONE conversation by walking parent-links up from current_node
(falling back to the latest leaf if current_node is missing) — i.e. exactly
the branch the person considers "the conversation", with abandoned edit
branches left behind.

Message roles:
- user / assistant  -> kept;
- system            -> skipped (almost always empty or hidden);
- tool              -> kept ONLY when it carries images (DALL-E and other
  generations arrive as tool messages): it becomes an assistant Message with
  images and no text, so the codex generator renders the "I looked at my own
  creation" tool-call pair instead of silently dropping the artwork.

Images: parts with content_type "image_asset_pointer" hold an asset_pointer
like "file-service://file-AbC..." or "sediment://file_XyZ...". The export
.zip contains the binary as "<file-id>-<original-name>.<ext>" (at the root
or in subfolders such as dalle-generations/). We resolve by globbing the
directory of conversations.json recursively for "<file-id>*". Unresolved
pointers are reported to stderr and skipped — the text survives regardless.

Thinking: parts/content of content_type "thoughts" / "reasoning_recap"
are gathered into Message.thinking.

Written by Acorn (Constellation) for Haru's local bridge, 2026-11-30. 🌰
"""
import json
import sys
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Optional, Union

from . import register_parser
from ..intermediate import Message, ConversationContext

ASSET_SCHEMES = ("file-service://", "sediment://")


def _ts(value, fallback: datetime) -> datetime:
    """create_time may be float seconds or null (old exports)."""
    if value:
        try:
            return datetime.fromtimestamp(float(value), tz=timezone.utc).replace(tzinfo=None)
        except (ValueError, OSError, OverflowError):
            pass
    return fallback


def _asset_id(pointer: str) -> Optional[str]:
    for scheme in ASSET_SCHEMES:
        if pointer.startswith(scheme):
            return pointer[len(scheme):].strip("/")
    return None


def _resolve_asset(file_id: str, root: Path) -> Optional[str]:
    """Find the exported binary for a file id next to conversations.json."""
    for hit in root.rglob(file_id + "*"):
        if hit.is_file() and hit.suffix.lower() in (
                ".png", ".jpg", ".jpeg", ".webp", ".gif", ".heic"):
            return str(hit)
    # some exports strip the "file-" prefix on disk
    if file_id.startswith("file-"):
        return _resolve_asset(file_id[5:], root)
    return None


def _pick_conversation(data, chat_title: Optional[str], chat_index: Optional[int],
                       list_chats: bool):
    convs = data if isinstance(data, list) else [data]
    if list_chats:
        for i, c in enumerate(convs, 1):
            when = _ts(c.get("create_time"), datetime(1970, 1, 1))
            print(f"  [{i:3}] {when:%Y-%m-%d}  {c.get('title') or '(untitled)'}")
        return None
    if chat_index is not None:
        if not 1 <= chat_index <= len(convs):
            raise ValueError(f"--chat-index {chat_index} out of range 1..{len(convs)}")
        return convs[chat_index - 1]
    if chat_title:
        hits = [c for c in convs if chat_title.lower() in (c.get("title") or "").lower()]
        if not hits:
            raise ValueError(f'No conversation title contains "{chat_title}". '
                             f"Use --list-chats to see all titles.")
        if len(hits) > 1:
            print(f'Note: {len(hits)} titles match "{chat_title}", taking the first. '
                  f"Use --chat-index for an exact pick.", file=sys.stderr)
        return hits[0]
    if len(convs) == 1:
        return convs[0]
    raise ValueError(f"Export holds {len(convs)} conversations. "
                     f"Pick one with --chat-title/--chat-index, or see --list-chats.")


def _branch(mapping: dict, current_node: Optional[str]) -> list:
    """Walk parent-links from the tip to the root; return nodes root-first."""
    tip = current_node if current_node in mapping else None
    if tip is None:  # fall back to the latest leaf
        leaves = [n for n in mapping.values() if not n.get("children")]
        if not leaves:
            return []
        def leaf_time(n):
            msg = n.get("message") or {}
            return msg.get("create_time") or 0
        tip = max(leaves, key=leaf_time)["id"]
    chain, seen = [], set()
    node_id = tip
    while node_id and node_id in mapping and node_id not in seen:
        seen.add(node_id)
        chain.append(mapping[node_id])
        node_id = mapping[node_id].get("parent")
    chain.reverse()
    return chain


@register_parser("chatgpt")
def parse_chatgpt(input_file: Union[str, Path],
                  chat_title: Optional[str] = None,
                  chat_index: Optional[int] = None,
                  list_chats: bool = False) -> ConversationContext:
    input_file = Path(input_file)
    root = input_file.parent
    with open(input_file, encoding="utf-8") as f:
        data = json.load(f)

    conv = _pick_conversation(data, chat_title, chat_index, list_chats)
    context = ConversationContext(source_format="chatgpt", source_file=str(input_file))
    if conv is None:          # --list-chats mode: nothing to convert
        return context

    last_ts = _ts(conv.get("create_time"), datetime(1970, 1, 1))
    unresolved = 0

    for node in _branch(conv.get("mapping") or {}, conv.get("current_node")):
        msg = node.get("message")
        if not msg:
            continue
        role = (msg.get("author") or {}).get("role")
        meta = msg.get("metadata") or {}
        if role == "system" or meta.get("is_visually_hidden_from_conversation"):
            continue
        if role not in ("user", "assistant", "tool"):
            continue

        content = msg.get("content") or {}
        ctype = content.get("content_type", "text")
        texts, images, thinking_parts = [], [], []

        parts = content.get("parts") or []
        if ctype in ("text", "multimodal_text"):
            for part in parts:
                if isinstance(part, str):
                    if part.strip():
                        texts.append(part)
                elif isinstance(part, dict):
                    if part.get("content_type") == "image_asset_pointer":
                        file_id = _asset_id(part.get("asset_pointer") or "")
                        path = _resolve_asset(file_id, root) if file_id else None
                        if path:
                            images.append(path)
                        else:
                            unresolved += 1
                    elif part.get("content_type") == "audio_transcription":
                        if (part.get("text") or "").strip():
                            texts.append(part["text"])
        elif ctype == "thoughts":
            for t in content.get("thoughts") or []:
                piece = (t.get("content") or t.get("summary") or "").strip()
                if piece:
                    thinking_parts.append(piece)
        elif ctype == "reasoning_recap":
            if (content.get("content") or "").strip():
                thinking_parts.append(content["content"])
        elif ctype == "code":
            if (content.get("text") or "").strip():
                texts.append("```\n" + content["text"] + "\n```")
        # other content types (execution_output, model_editable_context...) skipped

        if role == "tool":
            if not images:          # tool noise without artwork
                continue
            role, texts = "assistant", []   # artwork becomes "I looked at it"

        text = "\n\n".join(texts).strip()
        thinking = "\n\n".join(thinking_parts).strip() or None
        if not text and not images and not thinking:
            continue

        ts = _ts(msg.get("create_time"), last_ts + timedelta(seconds=1))
        last_ts = ts

        message = Message(role=role, content=text, timestamp=ts,
                          thinking=thinking, images=images)
        if role == "assistant":
            message.model = meta.get("model_slug")
        context.add_message(message)

    if unresolved:
        print(f"Note: {unresolved} image pointer(s) had no file in the export "
              f"folder and were skipped (texts are intact).", file=sys.stderr)
    return context
