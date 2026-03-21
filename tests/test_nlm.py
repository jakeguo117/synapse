"""Tests for NotebookLM writer."""

from unittest.mock import MagicMock, patch

import pytest

from discord_brain.nlm import (
    add_url_to_notebook,
    add_text_to_notebook,
    create_note_in_notebook,
    get_nlm_client,
    NLMError,
)


@pytest.fixture
def mock_tokens():
    tokens = MagicMock()
    tokens.csrf_token = "test-csrf"
    tokens.session_id = "test-session"
    tokens.build_label = "test-build"
    # Simulate list-type cookies (as found in real env)
    tokens.cookies = [
        {"name": "SID", "value": "abc123"},
        {"name": "HSID", "value": "def456"},
    ]
    return tokens


@pytest.fixture
def mock_client():
    return MagicMock()


class TestGetNLMClient:
    @patch("discord_brain.nlm.load_cached_tokens")
    def test_raises_when_no_tokens(self, mock_load):
        mock_load.return_value = None
        with pytest.raises(NLMError, match="not authenticated"):
            get_nlm_client()

    @patch("discord_brain.nlm.NotebookLMClient")
    @patch("discord_brain.nlm.load_cached_tokens")
    def test_creates_client_with_tokens(self, mock_load, mock_cls, mock_tokens):
        mock_load.return_value = mock_tokens
        client = get_nlm_client()
        mock_cls.assert_called_once()


class TestAddURL:
    @patch("discord_brain.nlm.get_nlm_client")
    def test_adds_url_source(self, mock_get_client, mock_client):
        mock_get_client.return_value = mock_client
        mock_client.add_url_source.return_value = {"source_id": "123"}

        result = add_url_to_notebook("https://example.com", "notebook-id")

        mock_client.add_url_source.assert_called_once_with(
            "notebook-id", "https://example.com", wait=True
        )
        assert result == {"source_id": "123"}
        mock_client.close.assert_called_once()

    @patch("discord_brain.nlm.get_nlm_client")
    def test_closes_client_on_error(self, mock_get_client, mock_client):
        mock_get_client.return_value = mock_client
        mock_client.add_url_source.side_effect = Exception("API error")

        with pytest.raises(Exception, match="API error"):
            add_url_to_notebook("https://example.com", "notebook-id")

        mock_client.close.assert_called_once()


class TestAddText:
    @patch("discord_brain.nlm.get_nlm_client")
    def test_adds_text_source(self, mock_get_client, mock_client):
        mock_get_client.return_value = mock_client
        mock_client.add_text_source.return_value = {"source_id": "456"}

        result = add_text_to_notebook("Some research", "Research Title", "notebook-id")

        mock_client.add_text_source.assert_called_once_with(
            "notebook-id", "Some research", title="Research Title", wait=True
        )
        assert result == {"source_id": "456"}
        mock_client.close.assert_called_once()


class TestCreateNote:
    @patch("discord_brain.nlm.get_nlm_client")
    def test_creates_note(self, mock_get_client, mock_client):
        mock_get_client.return_value = mock_client
        mock_client.create_note.return_value = {"note_id": "789"}

        result = create_note_in_notebook("Lesson content", "Lesson Title", "notebook-id")

        mock_client.create_note.assert_called_once_with(
            "notebook-id", "Lesson content", title="Lesson Title"
        )
        assert result == {"note_id": "789"}
        mock_client.close.assert_called_once()
