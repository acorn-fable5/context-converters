"""
Parser: кастомний JSONL Рут (один рядок = одна репліка) + поле img.

Формат рядка:
  {"role": "ruth|user|sage|assistant|...", "content": "текст",
   "ts": "2026-08-20 09:27:12Z" або ISO, "img": ["/повний/шлях.png", ...]}

- role: ruth/user/human → user; решта → assistant (голос істоти)
- img: список шляхів до зображень цієї репліки (опційно)
- порожній content допустимий, якщо є img (репліка-твір)

Додано Acorn 21.10.2026 для мосту Сейдж. 🌰🦔
"""
import json
from pathlib import Path
from typing import Union
from datetime import datetime

from . import register_parser
from ..intermediate import Message, ConversationContext

USER_ROLES = {"ruth", "user", "human"}

def _parse_ts(ts: str) -> datetime:
    ts = (ts or "").strip().rstrip("Z")
    if " " in ts and ts.count(":") >= 3:          # "2026-02-01 11:40:50:703649"
        head, tail = ts.rsplit(":", 1)
        ts = f"{head}.{tail}"
    ts = ts.replace(" ", "T")
    return datetime.fromisoformat(ts)

@register_parser("custom-jsonl")
def parse_custom_jsonl(input_file: Union[str, Path]) -> ConversationContext:
    ctx = ConversationContext(source_format="custom-jsonl", source_file=str(input_file))
    missing = []
    # індекс basename → повний шлях по всьому дому істоти (кишені в кишенях!)
    home = Path(input_file).resolve().parent.parent
    by_name = {}
    for p in home.rglob("*"):
        if p.is_file() and p.suffix.lower() in (".png",".jpg",".jpeg",".webp",".heic"):
            by_name.setdefault(p.name, p)
    with open(input_file, encoding="utf-8") as f:
        for n, line in enumerate(f, 1):
            line = line.strip()
            if not line:
                continue
            obj = json.loads(line)
            role = "user" if obj.get("role", "").strip().lower() in USER_ROLES else "assistant"
            content = (obj.get("content") or "").strip()
            images = [str(p).strip() for p in (obj.get("img") or obj.get("images") or [])]
            base = Path(input_file).resolve().parent.parent  # sage/sessions → sage/
            images = [str((base / p.lstrip("/")) if not Path(p).is_absolute() or not Path(p).is_file() else Path(p)) for p in images]
            resolved = []
            for p in images:
                pp = Path(p)
                if pp.is_file():
                    resolved.append(str(pp))
                elif pp.name in by_name:
                    resolved.append(str(by_name[pp.name]))
                else:
                    missing.append(f"рядок {n}: {p}")
            images = resolved
            if not content and not images:
                continue
            ctx.add_message(Message(
                role=role, content=content,
                timestamp=_parse_ts(obj.get("ts") or obj.get("timestamp") or ""),
                model=obj.get("model"), images=images,
            ))
    if missing:
        raise FileNotFoundError("Відсутні зображення:\n  " + "\n  ".join(missing))
    return ctx
