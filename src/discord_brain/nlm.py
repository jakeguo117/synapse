"""NotebookLM writer — wrapper around notebooklm_tools for adding content."""

import logging

from notebooklm_tools import NotebookLMClient
from notebooklm_tools.core.auth import load_cached_tokens

logger = logging.getLogger(__name__)


class NLMError(Exception):
    """NotebookLM operation error."""


def _normalize_cookies(raw_cookies) -> dict[str, str]:
    """Convert cookies to dict format regardless of storage format."""
    if isinstance(raw_cookies, dict):
        return raw_cookies
    if isinstance(raw_cookies, list):
        return {c["name"]: c["value"] for c in raw_cookies if "name" in c and "value" in c}
    raise NLMError(f"Unexpected cookie format: {type(raw_cookies)}")


def get_nlm_client() -> NotebookLMClient:
    """Get an authenticated NotebookLM client.

    Raises NLMError if not authenticated.
    """
    tokens = load_cached_tokens()
    if not tokens:
        raise NLMError(
            "NotebookLM not authenticated. Run 'nlm login' in your terminal."
        )

    cookies = _normalize_cookies(tokens.cookies)
    return NotebookLMClient(
        cookies=cookies,
        csrf_token=tokens.csrf_token,
        session_id=tokens.session_id,
        build_label=tokens.build_label,
    )


def add_url_to_notebook(url: str, notebook_id: str) -> dict | None:
    """Add a URL source to a notebook."""
    client = get_nlm_client()
    try:
        return client.add_url_source(notebook_id, url, wait=True)
    finally:
        client.close()


def add_text_to_notebook(text: str, title: str, notebook_id: str) -> dict | None:
    """Add text as a source to a notebook."""
    client = get_nlm_client()
    try:
        return client.add_text_source(notebook_id, text, title=title, wait=True)
    finally:
        client.close()


def create_note_in_notebook(content: str, title: str, notebook_id: str) -> dict | None:
    """Create a note (annotation) in a notebook."""
    client = get_nlm_client()
    try:
        return client.create_note(notebook_id, content, title=title)
    finally:
        client.close()
