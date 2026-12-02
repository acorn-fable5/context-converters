"""
Input format parsers.

Each parser reads a specific chat export format and converts it
to the intermediate Message format.
"""
from typing import Dict, Callable
from ..intermediate import ConversationContext

# Registry of available input parsers
# Format: {"format_name": parser_function}
PARSERS: Dict[str, Callable[[str], ConversationContext]] = {}


def register_parser(format_name: str):
    """Decorator to register an input parser."""
    def decorator(func: Callable[[str], ConversationContext]):
        PARSERS[format_name] = func
        return func
    return decorator


def get_parser(format_name: str) -> Callable[[str], ConversationContext]:
    """Get parser by format name."""
    if format_name not in PARSERS:
        available = ", ".join(PARSERS.keys())
        raise ValueError(f"Unknown input format: {format_name}. Available: {available}")
    return PARSERS[format_name]


def list_formats() -> list:
    """List available input formats."""
    return list(PARSERS.keys())


# Import parsers to register them
from . import perplexity
from . import nanogpt
from . import echoes
from . import custom
from . import custom_jsonl
from . import chatgpt
