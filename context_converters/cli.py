#!/usr/bin/env python3
"""
Context Converters CLI - Convert chat exports between formats.

Usage:
    python -m context_converters input.json --from perplexity --to claude-code
    python -m context_converters input.json --from nanogpt --to claude-code --output session.jsonl

Examples:
    # Convert Perplexity export to Claude Code session
    python -m context_converters perplexity_chat.json -f perplexity -t claude-code

    # Convert NanoGPT export with custom output path
    python -m context_converters nanogpt_chat.json -f nanogpt -t claude-code -o aurora_session.jsonl

    # Dry run to preview conversion
    python -m context_converters chat.json -f nanogpt -t claude-code --dry-run

    # List available formats
    python -m context_converters --list-formats
"""
import argparse
import sys
from pathlib import Path

from .input import get_parser, list_formats as list_input_formats
from .output import get_generator, list_formats as list_output_formats


def main():
    parser = argparse.ArgumentParser(
        description="Convert chat exports between formats",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__
    )

    parser.add_argument(
        "input_file",
        nargs="?",
        help="Path to input chat export file"
    )
    parser.add_argument(
        "-f", "--from",
        dest="input_format",
        help="Input format (chatgpt, perplexity, nanogpt, echoes, custom, custom-jsonl)"
    )
    parser.add_argument(
        "-t", "--to",
        dest="output_format",
        default="claude-code",
        help="Output format (default: claude-code)"
    )
    parser.add_argument(
        "-o", "--output",
        dest="output_file",
        help="Output file path (default: cc_<input_name>.<ext>)"
    )
    parser.add_argument(
        "--cwd",
        help="Working directory for Claude Code session"
    )
    parser.add_argument(
        "--model",
        dest="override_model",
        help="Override model for all assistant messages (ignores model from source file)"
    )
    parser.add_argument(
        "--thinking-separate",
        action="store_true",
        help="Add thinking blocks as separate entries"
    )
    parser.add_argument(
        "--thinking-embedded",
        action="store_true",
        help="Embed thinking in message as [thinking]...[/thinking]"
    )
    parser.add_argument(
        "--chat-title",
        help="chatgpt: pick the conversation whose title contains this text"
    )
    parser.add_argument(
        "--chat-index",
        type=int,
        help="chatgpt: pick the Nth conversation (1-based, see --list-chats)"
    )
    parser.add_argument(
        "--list-chats",
        action="store_true",
        help="chatgpt: list conversations in the export and exit"
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Preview conversion without writing file"
    )
    parser.add_argument(
        "--list-formats",
        action="store_true",
        help="List available input and output formats"
    )

    args = parser.parse_args()

    # Handle --list-formats
    if args.list_formats:
        print("Input formats:")
        for fmt in list_input_formats():
            print(f"  - {fmt}")
        print("\nOutput formats:")
        for fmt in list_output_formats():
            print(f"  - {fmt}")
        return 0

    # Validate required arguments
    if not args.input_file:
        parser.error("input_file is required (unless using --list-formats)")

    if not args.input_format:
        parser.error("--from/-f input format is required")

    input_path = Path(args.input_file)
    if not input_path.exists():
        print(f"Error: Input file not found: {args.input_file}")
        return 1

    # Determine output file
    if args.output_file:
        output_file = args.output_file
    else:
        # Default: cc_<input_name>.jsonl in same directory
        output_file = str(input_path.parent / f"cc_{input_path.stem}.jsonl")

    print(f"Converting: {args.input_file}")
    print(f"  From: {args.input_format}")
    print(f"  To: {args.output_format}")
    print(f"  Output: {output_file}")

    if args.dry_run:
        print("  (DRY RUN - no file will be written)")

    try:
        # Parse input
        parser_func = get_parser(args.input_format)
        import inspect
        extra = {"chat_title": args.chat_title, "chat_index": args.chat_index,
                 "list_chats": args.list_chats}
        accepted = inspect.signature(parser_func).parameters
        kwargs = {k: v for k, v in extra.items() if k in accepted and v}
        context = parser_func(args.input_file, **kwargs)
        if args.list_chats:
            return 0
        print(f"  Parsed {len(context)} messages")

        if args.dry_run:
            # Show preview
            print("\nPreview (first 3 messages):")
            for i, msg in enumerate(context.messages[:3]):
                content_preview = msg.content[:80].replace('\n', ' ')
                print(f"  [{msg.role}] {content_preview}...")
            return 0

        # Generate output
        generator_func = get_generator(args.output_format)
        options = {
            "cwd": args.cwd,
            "override_model": args.override_model,
            "thinking_separate": args.thinking_separate,
            "thinking_embedded": args.thinking_embedded
        }
        count = generator_func(context, output_file, options)

        print(f"\nSuccess! Converted {count} entries")
        return 0

    except Exception as e:
        print(f"Error: {e}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
