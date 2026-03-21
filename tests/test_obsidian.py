"""Tests for Obsidian vault writer."""

import os
from pathlib import Path

import pytest

from discord_brain.obsidian import write_note
from discord_brain.router import RoutingDecision
from discord_brain.templates import render_note


@pytest.fixture
def tmp_vault(tmp_path):
    """Create a temporary vault directory."""
    return tmp_path


@pytest.fixture
def thought_decision():
    return RoutingDecision(
        destination="obsidian",
        content_type="thought",
        title="API design idea",
        tags=["coding", "api"],
        processed_content="Think about RESTful patterns for the new service.",
        notebook_target="",
        provider_used="deepseek",
        timestamp="2026-03-21T14:30:00+00:00",
    )


@pytest.fixture
def todo_decision():
    return RoutingDecision(
        destination="obsidian",
        content_type="todo",
        title="Weekly errands",
        tags=["errands", "personal"],
        processed_content="- [ ] Buy groceries\n- [ ] Pick up dry cleaning",
        notebook_target="",
        provider_used="deepseek",
        timestamp="2026-03-21T14:30:00+00:00",
    )


@pytest.fixture
def journal_decision():
    return RoutingDecision(
        destination="obsidian",
        content_type="journal",
        title="Morning reflection",
        tags=["daily"],
        processed_content="Today I want to focus on shipping the bot MVP.",
        notebook_target="",
        provider_used="mimo",
        timestamp="2026-03-21T08:00:00+00:00",
    )


# --- render_note tests ---


class TestRenderNote:
    def test_thought_has_frontmatter(self, thought_decision):
        content = render_note(thought_decision)
        assert content.startswith("---\n")
        assert "title: API design idea" in content
        assert "tags:" in content
        assert "  - coding" in content
        assert "  - api" in content
        assert "source: discord-brain" in content

    def test_thought_has_body(self, thought_decision):
        content = render_note(thought_decision)
        assert "Think about RESTful patterns" in content

    def test_todo_has_checklist(self, todo_decision):
        content = render_note(todo_decision)
        assert "- [ ] Buy groceries" in content
        assert "- [ ] Pick up dry cleaning" in content

    def test_journal_renders(self, journal_decision):
        content = render_note(journal_decision)
        assert "Morning reflection" in content
        assert "shipping the bot MVP" in content


# --- write_note tests ---


class TestWriteNote:
    def test_creates_file_in_correct_folder(self, tmp_vault, thought_decision):
        filepath = write_note(thought_decision, tmp_vault)
        assert filepath.exists()
        assert filepath.parent.name == "Inbox"

    def test_todo_goes_to_todos_folder(self, tmp_vault, todo_decision):
        filepath = write_note(todo_decision, tmp_vault)
        assert filepath.parent.name == "Todos"

    def test_journal_goes_to_journal_folder(self, tmp_vault, journal_decision):
        filepath = write_note(journal_decision, tmp_vault)
        assert filepath.parent.name == "Journal"

    def test_file_has_md_extension(self, tmp_vault, thought_decision):
        filepath = write_note(thought_decision, tmp_vault)
        assert filepath.suffix == ".md"

    def test_file_contains_frontmatter(self, tmp_vault, thought_decision):
        filepath = write_note(thought_decision, tmp_vault)
        content = filepath.read_text()
        assert content.startswith("---\n")
        assert "title: API design idea" in content

    def test_creates_folder_if_missing(self, tmp_vault, thought_decision):
        inbox = tmp_vault / "Inbox"
        assert not inbox.exists()
        write_note(thought_decision, tmp_vault)
        assert inbox.exists()

    def test_no_duplicate_filenames(self, tmp_vault, thought_decision):
        path1 = write_note(thought_decision, tmp_vault)
        path2 = write_note(thought_decision, tmp_vault)
        assert path1 != path2
        assert path1.exists()
        assert path2.exists()

    def test_unknown_content_type_defaults_to_inbox(self, tmp_vault):
        decision = RoutingDecision(
            destination="obsidian",
            content_type="unknown_type",
            title="Mystery note",
            tags=[],
            processed_content="Something",
            notebook_target="",
            timestamp="2026-03-21T14:30:00+00:00",
        )
        filepath = write_note(decision, tmp_vault)
        assert filepath.parent.name == "Inbox"
