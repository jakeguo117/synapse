"""Obsidian vault writer — atomic file I/O with proper markdown formatting."""

import logging
import os
import re
from datetime import datetime, timezone
from pathlib import Path

from discord_brain.config import CONTENT_TYPE_FOLDERS
from discord_brain.router import RoutingDecision
from discord_brain.templates import render_note

logger = logging.getLogger(__name__)

# Default folder for unknown content types
DEFAULT_FOLDER = "Inbox"


def _slugify(text: str) -> str:
    """Convert text to a safe filename slug."""
    # Remove special characters, keep alphanumeric, spaces, hyphens
    slug = re.sub(r"[^\w\s-]", "", text)
    slug = re.sub(r"\s+", " ", slug).strip()
    return slug[:80]  # Cap at 80 chars


def _generate_filename(decision: RoutingDecision) -> str:
    """Generate a unique filename: '2026-03-21 API design idea.md'."""
    now = datetime.now(timezone.utc)
    date_prefix = now.strftime("%Y-%m-%d")
    title_slug = _slugify(decision.title)
    return f"{date_prefix} {title_slug}.md"


def _ensure_unique(filepath: Path) -> Path:
    """If file exists, append a counter to make it unique."""
    if not filepath.exists():
        return filepath

    stem = filepath.stem
    suffix = filepath.suffix
    parent = filepath.parent
    counter = 2

    while True:
        new_path = parent / f"{stem} ({counter}){suffix}"
        if not new_path.exists():
            return new_path
        counter += 1


def write_note(decision: RoutingDecision, vault_path: Path) -> Path:
    """Write an Obsidian note to the vault. Returns the file path.

    Uses atomic write: writes to .tmp file first, then renames.
    """
    # Determine folder
    folder_name = CONTENT_TYPE_FOLDERS.get(decision.content_type, DEFAULT_FOLDER)
    folder = vault_path / folder_name
    folder.mkdir(parents=True, exist_ok=True)

    # Generate unique filename
    filename = _generate_filename(decision)
    filepath = _ensure_unique(folder / filename)

    # Render content
    content = render_note(decision)

    # Atomic write: write to temp, then rename
    tmp_path = filepath.with_suffix(".tmp")
    try:
        tmp_path.write_text(content, encoding="utf-8")
        os.replace(str(tmp_path), str(filepath))
    except Exception:
        # Clean up temp file on failure
        tmp_path.unlink(missing_ok=True)
        raise

    logger.info("Wrote note to %s", filepath)
    return filepath
