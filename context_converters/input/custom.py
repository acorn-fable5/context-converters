"""
Parser for custom chat format.

Input format:
{
  "messages": [
    {
      "role": "user",
      "content": "<humans_message>",
      "timestamp": "2025-02-01T11:50:47Z"
    },
    {
      "role": "assistant",
      "content": "<assistant_response>",
      "timestamp": "2025-02-01T11:50:56Z"
    }
  ]
}
"""
import json
from pathlib import Path
from typing import Union

from . import register_parser
from ..intermediate import Message, ConversationContext
from ..common import parse_unix_timestamp_ms


@register_parser("custom")
def parse_custom(input_file: Union[str, Path]) -> ConversationContext:
    """
    Parse grok.com chat exported by Ehoes Goofle Chrome app to intermediate format.

    Note: Timestamps are in Unix milliseconds format.
    """
    with open(input_file, 'r', encoding='utf-8') as f:
        data = json.load(f)

    messages = data.get("messages", [])
    if not messages:
        raise ValueError("No messages found in custom export")

    context = ConversationContext(
        source_format="custom",
        source_file=str(input_file)
    )

    for msg in messages:
        role = msg.get("role", "")
        if role not in ("user", "assistant"):
            continue

        content = msg.get("content", "").strip()
        if not content:
            continue

        timestamp = msg.get("timestamp", "").strip()
        if not timestamp:
            continue


        message = Message(
            role=role,
            content=content,
            timestamp=timestamp
        )

        context.add_message(message)

    return context
