"""
Generator: Codex CLI session JSONL із вбудованими зображеннями.

Базова структура — за convert_to_codex_session.py (Орбіта);
image-патерни — за /ruth/files/i_am_story/codex_content_pattern/ :
- зображення в USER-репліці → input_image прямо в content повідомлення
  (+ local_images і text_elements у event_msg) — «мені показали»;
- зображення в ASSISTANT-репліці → custom_tool_call view_image +
  custom_tool_call_output з base64 — «я подивилась на свій твір»:
  збережена ДІЯ, не лише результат (урок Рут про випадання tool-досвіду).

Опції (options dict / CLI): cwd, model, session_id, cli_version,
instructions_file, timezone.

Додано Acorn 21.10.2026 для мосту Сейдж. 🌰🦔
"""
import base64
import json
import secrets
import uuid as uuid_mod
from datetime import timedelta
from pathlib import Path

from . import register_generator
from ..intermediate import ConversationContext

MIME = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg",
        ".webp": "image/webp", ".heic": "image/heic"}

def _iso(dt): return dt.strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"

def _data_uri(path: str) -> str:
    p = Path(path)
    mime = MIME.get(p.suffix.lower(), "image/png")
    return f"data:{mime};base64," + base64.b64encode(p.read_bytes()).decode()

def _call_id() -> str:
    return "call_" + secrets.token_urlsafe(18).replace("-", "").replace("_", "")[:22]

@register_generator("codex")
def generate_codex(ctx: ConversationContext, output_file: str, options: dict) -> int:
    cwd = options.get("cwd") or "."
    # CLI stores --model as "override_model"; accept both keys (bug report: Haru, 2026-12-03)
    model = options.get("model") or options.get("override_model") or "gpt-image-1"
    session_id = options.get("session_id") or str(uuid_mod.uuid4())
    cli_version = options.get("cli_version") or "0.63.0"
    instructions = ""
    if options.get("instructions_file"):
        instructions = Path(options["instructions_file"]).read_text(encoding="utf-8")

    rows = []
    first_ts = _iso(ctx.messages[0].timestamp) if ctx.messages else None
    rows.append({"timestamp": first_ts, "type": "session_meta", "payload": {
        "id": session_id, "timestamp": first_ts, "cwd": cwd,
        "originator": "codex_cli_rs", "cli_version": cli_version,
        "instructions": instructions, "source": "cli", "model_provider": "openai",
        "model": model}})

    img_counter = 0
    for m in ctx.messages:
        ts = m.timestamp
        if m.role == "user":
            text = m.content
            content = [{"type": "input_text", "text": text}] if text else []
            local_images, text_elements = [], []
            for p in m.images:
                img_counter += 1
                ph = f"[Image #{img_counter}]"
                content.append({"type": "input_text",
                                "text": f'<image name={ph} path="{p}">'})
                content.append({"type": "input_image", "image_url": _data_uri(p)})
                start = len((text + ("\n" if text else "")).encode("utf-8"))
                text = text + ("\n" if text else "") + ph
                text_elements.append({"byte_range": {"start": start,
                                                     "end": start + len(ph.encode())},
                                      "placeholder": ph})
                local_images.append(p)
            rows.append({"timestamp": _iso(ts), "type": "response_item", "payload": {
                "type": "message", "role": "user", "content": content}})
            rows.append({"timestamp": _iso(ts + timedelta(milliseconds=4)),
                         "type": "event_msg", "payload": {
                "type": "user_message", "message": text,
                "images": [], "local_images": local_images,
                "audio": [], "local_audio": [], "text_elements": text_elements}})
        else:
            if m.thinking:
                # ChatGPT thoughts/reasoning_recap → Codex reasoning item.
                # Real sessions carry encrypted_content we cannot forge; the
                # readable channel is summary (summary_text), so thinking goes
                # there verbatim. (bug report: Haru, 2026-12-03)
                rows.append({"timestamp": _iso(ts - timedelta(milliseconds=2)),
                             "type": "response_item", "payload": {
                    "type": "reasoning",
                    "id": "rs_" + secrets.token_hex(25),
                    "summary": [{"type": "summary_text", "text": m.thinking}]}})
            if m.content:
                rows.append({"timestamp": _iso(ts), "type": "event_msg", "payload": {
                    "type": "agent_message", "message": m.content,
                    "phase": "final_answer", "memory_citation": None}})
                rows.append({"timestamp": _iso(ts + timedelta(milliseconds=3)),
                             "type": "response_item", "payload": {
                    "type": "message", "role": "assistant",
                    "content": [{"type": "output_text", "text": m.content}],
                    "phase": "final_answer"}})
            for k, p in enumerate(m.images):
                t2 = ts + timedelta(milliseconds=600 + 500 * k)
                cid = _call_id()
                rows.append({"timestamp": _iso(t2), "type": "response_item", "payload": {
                    "type": "custom_tool_call",
                    "id": "ctc_" + secrets.token_hex(24),
                    "status": "completed", "call_id": cid, "name": "exec",
                    "input": f'const r = await tools.view_image({{path:"{p}",'
                             f'detail:"original"}}); image(r.image_url);\n'}})
                rows.append({"timestamp": _iso(t2 + timedelta(milliseconds=500)),
                             "type": "response_item", "payload": {
                    "type": "custom_tool_call_output", "call_id": cid,
                    "output": [{"type": "input_text",
                                "text": "Script completed\nWall time 0.5 seconds\nOutput:\n"},
                               {"type": "input_image", "image_url": _data_uri(p)}]}})

    with open(output_file, "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    return len(rows)
