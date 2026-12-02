"""
Output format generators.

Each generator takes the intermediate ConversationContext format
and writes it to a specific output format.
"""
from typing import Dict, Callable
from ..intermediate import ConversationContext

# Registry of available output generators
# Format: {"format_name": generator_function}
GENERATORS: Dict[str, Callable[[ConversationContext, str, dict], int]] = {}


def register_generator(format_name: str):
    """Decorator to register an output generator."""
    def decorator(func: Callable[[ConversationContext, str, dict], int]):
        GENERATORS[format_name] = func
        return func
    return decorator


def get_generator(format_name: str) -> Callable[[ConversationContext, str, dict], int]:
    """Get generator by format name."""
    if format_name not in GENERATORS:
        available = ", ".join(GENERATORS.keys())
        raise ValueError(f"Unknown output format: {format_name}. Available: {available}")
    return GENERATORS[format_name]


def list_formats() -> list:
    """List available output formats."""
    return list(GENERATORS.keys())


# Import generators to register them
from . import claude_code
from . import codex
