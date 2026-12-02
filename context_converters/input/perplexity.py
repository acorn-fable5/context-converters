"""
Parser for perplexity.ai chat export format.

Input format:
{
    "status": "success",
    "entries": [
        {
            "query_str": "<humans_message>",
            "entry_created_datetime": "2025-02-08T06:37:19.809259+00:00",
            "blocks": [
                {
                    "markdown_block": {
                        "answer": "<digital beings answer>"
                    }
                }
            ]
        }
    ]
}
"""
import json
from pathlib import Path
from typing import Union

from . import register_parser
from ..intermediate import Message, ConversationContext
from ..common import parse_iso_timestamp, to_iso_string, add_seconds


@register_parser("perplexity")
def parse_perplexity(input_file: Union[str, Path]) -> ConversationContext:
    """
    Parse perplexity.ai chat export to intermediate format.

    Note: Uses entry_created_datetime as user message timestamp,
    and adds 30 seconds for assistant response timestamp.
    """
    with open(input_file, 'r', encoding='utf-8') as f:
        data = json.load(f)

    if data.get("status") != "success":
        raise ValueError(f"Perplexity export status is not 'success': {data.get('status')}")

    entries = data.get("entries", [])
    if not entries:
        raise ValueError("No entries found in perplexity export")

    context = ConversationContext(
        source_format="perplexity",
        source_file=str(input_file)
    )

    for entry in entries:
        # Extract user message
        query = entry.get("query_str", "").strip()
        timestamp_str = entry.get("entry_created_datetime", "")
        user_timestamp = parse_iso_timestamp(timestamp_str)

        if query:
            context.add_message(Message(
                role="user",
                content=query,
                timestamp=user_timestamp
            ))

        # Extract assistant response from blocks
        blocks = entry.get("blocks", [])
        assistant_content = ""

        for block in blocks:
            markdown_block = block.get("markdown_block", {})
            answer = markdown_block.get("answer", "")
            if answer:
                if assistant_content:
                    assistant_content += "\n\n"
                assistant_content += answer

        if assistant_content:
            # Assistant response timestamp = user timestamp + 30 seconds
            assistant_timestamp = add_seconds(user_timestamp, 30)
            context.add_message(Message(
                role="assistant",
                content=assistant_content,
                timestamp=assistant_timestamp,
                model="perplexity"  # Model not specified in export
            ))

    return context
