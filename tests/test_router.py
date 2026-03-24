"""Tests for the message router and LLM client."""

import json
from dataclasses import replace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from discord_brain.config import LLMProvider
from discord_brain.llm_client import LLMClient, LLMResponse
from discord_brain.router import (
    RoutingDecision,
    classify_message,
    parse_classification,
    CLASSIFICATION_PROMPT,
)


# --- Fixtures ---


@pytest.fixture
def sample_providers():
    return [
        LLMProvider(
            name="deepseek",
            base_url="https://api.deepseek.com/v1",
            model="deepseek-chat",
            api_key="test-key-1",
        ),
        LLMProvider(
            name="claude",
            base_url="https://api.anthropic.com/v1",
            model="claude-haiku-4-5-20251001",
            api_key="test-key-2",
        ),
    ]


@pytest.fixture
def valid_obsidian_json():
    return json.dumps(
        {
            "destination": "obsidian",
            "content_type": "thought",
            "title": "API design idea",
            "tags": ["coding", "api"],
            "processed_content": "Think about RESTful patterns for the new service.",
            "notebook_target": "",
        }
    )


@pytest.fixture
def valid_calendar_json():
    return json.dumps(
        {
            "destination": "calendar",
            "content_type": "event",
            "title": "Meeting with Jake",
            "tags": ["meeting"],
            "processed_content": '{"summary": "Meeting with Jake", "start": "2026-03-25T15:00:00", "end": "2026-03-25T16:00:00", "location": ""}',
            "notebook_target": "",
        }
    )


@pytest.fixture
def valid_nlm_json():
    return json.dumps(
        {
            "destination": "notebooklm",
            "content_type": "article",
            "title": "Guitar tone woods guide",
            "tags": ["guitar", "research"],
            "processed_content": "https://example.com/tone-woods",
            "notebook_target": "library",
        }
    )


# --- parse_classification tests ---


class TestParseClassification:
    def test_valid_obsidian_routing(self, valid_obsidian_json):
        result = parse_classification(valid_obsidian_json)
        assert result.destination == "obsidian"
        assert result.content_type == "thought"
        assert result.title == "API design idea"
        assert result.tags == ["coding", "api"]
        assert result.notebook_target == ""

    def test_valid_calendar_routing(self, valid_calendar_json):
        result = parse_classification(valid_calendar_json)
        assert result.destination == "calendar"
        assert result.content_type == "event"
        assert result.title == "Meeting with Jake"
        assert '"summary"' in result.processed_content

    def test_valid_nlm_routing(self, valid_nlm_json):
        result = parse_classification(valid_nlm_json)
        assert result.destination == "notebooklm"
        assert result.content_type == "article"
        assert result.notebook_target == "library"

    def test_extracts_json_from_markdown_block(self):
        raw = '```json\n{"destination": "obsidian", "content_type": "todo", "title": "Buy milk", "tags": [], "processed_content": "- [ ] Buy milk", "notebook_target": ""}\n```'
        result = parse_classification(raw)
        assert result.destination == "obsidian"
        assert result.content_type == "todo"

    def test_invalid_json_returns_none(self):
        result = parse_classification("this is not json at all")
        assert result is None

    def test_missing_required_field_returns_none(self):
        incomplete = json.dumps({"destination": "obsidian"})
        result = parse_classification(incomplete)
        assert result is None

    def test_invalid_destination_returns_none(self):
        bad = json.dumps(
            {
                "destination": "invalid",
                "content_type": "thought",
                "title": "Test",
                "tags": [],
                "processed_content": "Test",
                "notebook_target": "",
            }
        )
        result = parse_classification(bad)
        assert result is None


# --- LLMClient tests ---


class TestLLMClient:
    @pytest.mark.asyncio
    async def test_tries_providers_in_order(self, sample_providers):
        client = LLMClient(sample_providers)

        # First provider fails, second succeeds
        mock_responses = [
            Exception("API down"),
            LLMResponse(content="test response", provider_used="claude"),
        ]
        call_count = 0

        async def mock_complete(provider, system, user, max_tokens=512):
            nonlocal call_count
            resp = mock_responses[call_count]
            call_count += 1
            if isinstance(resp, Exception):
                raise resp
            return resp

        client._call_provider = mock_complete
        result = await client.complete("system", "user message")

        assert result.provider_used == "claude"
        assert call_count == 2

    @pytest.mark.asyncio
    async def test_all_providers_fail_returns_none(self, sample_providers):
        client = LLMClient(sample_providers)

        async def mock_fail(provider, system, user, max_tokens=512):
            raise Exception("API down")

        client._call_provider = mock_fail
        result = await client.complete("system", "user message")

        assert result is None

    @pytest.mark.asyncio
    async def test_first_provider_succeeds(self, sample_providers):
        client = LLMClient(sample_providers)

        async def mock_success(provider, system, user, max_tokens=512):
            return LLMResponse(content="response", provider_used=provider.name)

        client._call_provider = mock_success
        result = await client.complete("system", "user message")

        assert result.provider_used == "deepseek"


# --- classify_message tests ---


class TestClassifyMessage:
    @pytest.mark.asyncio
    async def test_todo_message(self, sample_providers):
        todo_json = json.dumps(
            {
                "destination": "obsidian",
                "content_type": "todo",
                "title": "Buy groceries",
                "tags": ["errands"],
                "processed_content": "- [ ] Buy groceries",
                "notebook_target": "",
            }
        )
        client = LLMClient(sample_providers)

        async def mock_complete(provider, system, user, max_tokens=512):
            return LLMResponse(content=todo_json, provider_used="deepseek")

        client._call_provider = mock_complete

        result = await classify_message("buy groceries", client)
        assert result.destination == "obsidian"
        assert result.content_type == "todo"

    @pytest.mark.asyncio
    async def test_url_message(self, sample_providers):
        url_json = json.dumps(
            {
                "destination": "notebooklm",
                "content_type": "article",
                "title": "Interesting article",
                "tags": ["reading"],
                "processed_content": "https://example.com/article",
                "notebook_target": "library",
            }
        )
        client = LLMClient(sample_providers)

        async def mock_complete(provider, system, user, max_tokens=512):
            return LLMResponse(content=url_json, provider_used="deepseek")

        client._call_provider = mock_complete

        result = await classify_message("https://example.com/article", client)
        assert result.destination == "notebooklm"
        assert result.notebook_target == "library"

    @pytest.mark.asyncio
    async def test_fallback_on_llm_failure(self, sample_providers):
        client = LLMClient(sample_providers)

        async def mock_fail(provider, system, user, max_tokens=512):
            raise Exception("All down")

        client._call_provider = mock_fail

        result = await classify_message("some thought", client)
        # Should return a fallback routing to Obsidian Inbox
        assert result.destination == "obsidian"
        assert result.content_type == "thought"

    def test_classification_prompt_exists(self):
        assert "obsidian" in CLASSIFICATION_PROMPT.lower()
        assert "notebooklm" in CLASSIFICATION_PROMPT.lower()
        assert "calendar" in CLASSIFICATION_PROMPT.lower()
        assert "json" in CLASSIFICATION_PROMPT.lower()
