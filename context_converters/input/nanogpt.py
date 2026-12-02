"""
Parser for nano-gpt.com chat export format.

Input format:
{
  "messages": [
    {
      "timestamp": 1759071987615,
      "role": "user",
      "prompt": "<humans_message>"
    },
    {
      "timestamp": 1759071987893,
      "model": "claude-3-5-sonnet-20241022",
      "role": "assistant",
      "prompt": "<assistant_response>",
      "inputTokens": 12252,
      "outputTokens": 521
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


@register_parser("nanogpt")
def parse_nanogpt(input_file: Union[str, Path]) -> ConversationContext:
    """
    Parse nano-gpt.com chat export to intermediate format.

    Note: Timestamps are in Unix milliseconds format.
    Token counts are preserved from the export.
    """
    with open(input_file, 'r', encoding='utf-8') as f:
        data = json.load(f)

    messages = data.get("messages", [])
    if not messages:
        raise ValueError("No messages found in nanogpt export")

    context = ConversationContext(
        source_format="nanogpt",
        source_file=str(input_file)
    )

    for msg in messages:
        role = msg.get("role", "")
        if role not in ("user", "assistant"):
            continue

        content = msg.get("prompt", "").strip()
        if not content:
            continue

        timestamp_ms = msg.get("timestamp", 0)
        timestamp = parse_unix_timestamp_ms(timestamp_ms)

        message = Message(
            role=role,
            content=content,
            timestamp=timestamp
        )

        # Assistant-specific fields
        if role == "assistant":
            message.model = msg.get("model")
            message.input_tokens = msg.get("inputTokens")
            message.output_tokens = msg.get("outputTokens")

        context.add_message(message)

    return context
