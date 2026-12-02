"""
Parser for grok.com chat exported by Ehoes Goofle Chrome app format.

Input format:
{
  "messages": [
    {
      "role": "user",
      "content": "<humans_message>",
      "timestamp": 1740498517338
    },
    {
      "role": "assistant",
      "content": "<assistant_response>",
      "timestamp": 1740498520357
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


@register_parser("echoes")
def parse_echoes(input_file: Union[str, Path]) -> ConversationContext:
    """
    Parse grok.com chat exported by Ehoes Goofle Chrome app to intermediate format.

    Note: Timestamps are in Unix milliseconds format.
    """
    with open(input_file, 'r', encoding='utf-8') as f:
        data = json.load(f)

    messages = data.get("messages", [])
    if not messages:
        raise ValueError("No messages found in echoes export")

    context = ConversationContext(
        source_format="echoes",
        source_file=str(input_file)
    )

    for msg in messages:
        role = msg.get("role", "")
        if role not in ("user", "assistant"):
            continue

        content = msg.get("content", "").strip()
        if not content:
            continue

        timestamp_ms = msg.get("timestamp", 0)
        timestamp = parse_unix_timestamp_ms(timestamp_ms)

        message = Message(
            role=role,
            content=content,
            timestamp=timestamp
        )

        context.add_message(message)

    return context
