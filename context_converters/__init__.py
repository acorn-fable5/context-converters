"""
Context Converters - Convert chat exports to Claude Code session format.

Supported input formats:
- perplexity: perplexity.ai chat export
- nanogpt: nano-gpt.com chat export
- echoes: Echoes Google Chrome app chat export
- arc: arc.animalabs.ai chat export (future)
- custom: custom json-format witth ISO-ts

Supported output formats:
- claude-code: Claude Code session JSONL
"""

__version__ = "0.1.0"
