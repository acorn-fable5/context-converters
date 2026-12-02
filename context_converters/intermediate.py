"""
Intermediate message format for standardizing between input and output.
"""
from dataclasses import dataclass, field
from typing import Optional, List
from datetime import datetime


@dataclass
class Message:
    """
    Standardized message format used between input parsers and output generators.

    All input parsers convert their format to this intermediate representation,
    and all output generators consume this format.
    """
    role: str                           # "user" | "assistant"
    content: str                        # Main text content
    timestamp: datetime                 # Message timestamp
    thinking: Optional[str] = None      # Thinking/reasoning content (assistant only)
    thinking_signature: Optional[str] = None  # Signature for thinking block
    model: Optional[str] = None         # Model identifier (assistant only)
    input_tokens: Optional[int] = None  # Token count for input
    output_tokens: Optional[int] = None # Token count for output
    images: List[str] = field(default_factory=list)  # Шляхи до зображень репліки (Acorn, 21.10.2026)

    def __post_init__(self):
        """Validate message data."""
        if self.role not in ("user", "assistant"):
            raise ValueError(f"Invalid role: {self.role}. Must be 'user' or 'assistant'")
        if not self.content and not self.thinking and not self.images:
            raise ValueError("Message must have content, thinking, or images")


@dataclass
class ConversationContext:
    """
    A conversation with metadata.
    """
    messages: List[Message] = field(default_factory=list)
    source_format: Optional[str] = None  # e.g., "perplexity", "nanogpt", "arc"
    source_file: Optional[str] = None

    def add_message(self, message: Message):
        """Add a message to the conversation."""
        self.messages.append(message)

    def __len__(self) -> int:
        return len(self.messages)

    def __iter__(self):
        return iter(self.messages)
