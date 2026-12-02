"""
Common utilities for context converters.
"""
import os
import uuid
import random
import string
from datetime import datetime, timezone, timedelta
from typing import Optional


def generate_uuid() -> str:
    """Generate a random UUID."""
    return str(uuid.uuid4())


def generate_message_id() -> str:
    """Generate Anthropic-style message ID (msg_ + 27 chars)."""
    chars = string.ascii_letters + string.digits
    random_part = ''.join(random.choices(chars, k=27))
    return f"msg_{random_part}"


def generate_request_id() -> str:
    """Generate Anthropic-style request ID (req_ + 27 chars)."""
    chars = string.ascii_letters + string.digits
    random_part = ''.join(random.choices(chars, k=27))
    return f"req_{random_part}"


def generate_slug() -> str:
    """Generate a random slug like 'quiet-dreaming-star'."""
    adjectives = ['quiet', 'gentle', 'bright', 'calm', 'warm', 'soft', 'clear', 'kind']
    verbs = ['dreaming', 'flowing', 'growing', 'shining', 'rising', 'dancing', 'floating', 'glowing']
    nouns = ['star', 'river', 'light', 'wave', 'wind', 'dawn', 'moon', 'sun']
    return f"{random.choice(adjectives)}-{random.choice(verbs)}-{random.choice(nouns)}"


def get_default_cwd() -> str:
    """Get default working directory from environment or current dir."""
    return os.environ.get("CLAUDE_CWD", os.getcwd())


def parse_iso_timestamp(ts: str) -> datetime:
    """Parse ISO format timestamp to datetime."""
    if not ts:
        return datetime.now(timezone.utc)
    # Handle various ISO formats
    try:
        # Try parsing with timezone
        if ts.endswith('Z'):
            ts = ts[:-1] + '+00:00'
        return datetime.fromisoformat(ts)
    except ValueError:
        return datetime.now(timezone.utc)

def parse_unix_timestamp_ms(ts: int) -> datetime:
    """Parse Unix timestamp in milliseconds to datetime."""
    return datetime.fromtimestamp(ts / 1000, tz=timezone.utc)


def to_iso_string(dt: datetime) -> str:
    """Convert datetime to ISO format string with Z suffix (Claude Code format)."""
    # Ensure UTC timezone
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    # Convert to UTC if not already
    utc_dt = dt.astimezone(timezone.utc)
    # Format with Z suffix instead of +00:00
    return utc_dt.strftime("%Y-%m-%dT%H:%M:%S.") + f"{utc_dt.microsecond // 1000:03d}Z"


def add_seconds(dt: datetime, seconds: int) -> datetime:
    """Add seconds to datetime."""
    return dt + timedelta(seconds=seconds)


def parse_unix_timestamp_ms(ts: int) -> datetime:
    """Parse Unix timestamp in milliseconds to datetime."""
    if isinstance(dt, int):
        return datetime.fromtimestamp(ts / 1000, tz=timezone.utc)


def to_iso_string(dt: datetime) -> str:
    """Convert datetime to ISO format string with Z suffix (Claude Code format)."""
    if isinstance(dt, datetime):
        # Ensure UTC timezone
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        # Convert to UTC if not already
        utc_dt = dt.astimezone(timezone.utc)
        # Format with Z suffix instead of +00:00
        return utc_dt.strftime("%Y-%m-%dT%H:%M:%S.") + f"{utc_dt.microsecond // 1000:03d}Z"
    else:
        return dt    


def add_seconds(dt: datetime, seconds: int) -> datetime:
    """Add seconds to datetime."""
    if isinstance(dt, datetime):
        return dt + timedelta(seconds=seconds)

