"""Message classification and routing via cost-based LLM selection."""

import json
import logging
import re
from dataclasses import dataclass
from datetime import datetime, timezone

from discord_brain.llm_client import LLMClient

logger = logging.getLogger(__name__)

REQUIRED_FIELDS = {
    "destination",
    "content_type",
    "title",
    "tags",
    "processed_content",
    "notebook_target",
}

VALID_DESTINATIONS = {"obsidian", "notebooklm"}

CLASSIFICATION_PROMPT = """\
You are a message router. Classify the user's message and return ONLY a JSON object (no markdown, no explanation).

## Routing Rules

Route to **obsidian** (local notes):
- Quick thoughts, reflections, observations
- Journal entries, daily notes
- Todos, tasks, reminders
- Ideas, brainstorms
- Meeting notes

Route to **notebooklm** (research/knowledge base):
- URLs, articles, links to read
- Research topics to investigate
- Lessons learned, structured knowledge
- Study material, reference content

## Output Format

Return exactly this JSON structure:
{
  "destination": "obsidian" or "notebooklm",
  "content_type": "thought" | "journal" | "todo" | "idea" | "meeting" | "article" | "research" | "lesson",
  "title": "short descriptive title",
  "tags": ["tag1", "tag2"],
  "processed_content": "cleaned/formatted version of the message",
  "notebook_target": "" for obsidian, or "library" | "lessons" | "journal" for notebooklm
}

Rules:
- If the message contains a URL, route to notebooklm with content_type "article" and notebook_target "library"
- If unsure, default to obsidian with content_type "thought"
- Keep titles under 60 characters
- Generate 1-3 relevant tags
- For todos, format processed_content as markdown checklist items
- Return ONLY the JSON object, nothing else
"""


@dataclass(frozen=True)
class RoutingDecision:
    """Immutable routing decision from the classifier."""

    destination: str
    content_type: str
    title: str
    tags: list[str]
    processed_content: str
    notebook_target: str
    provider_used: str = ""
    timestamp: str = ""


def _make_fallback(message: str) -> RoutingDecision:
    """Create a fallback routing decision when classification fails."""
    return RoutingDecision(
        destination="obsidian",
        content_type="thought",
        title=message[:57] + "..." if len(message) > 60 else message,
        tags=["unclassified"],
        processed_content=message,
        notebook_target="",
        provider_used="fallback",
        timestamp=datetime.now(timezone.utc).isoformat(),
    )


def parse_classification(raw: str) -> RoutingDecision | None:
    """Parse LLM response into a RoutingDecision. Returns None on failure."""
    # Strip markdown code fences if present
    cleaned = raw.strip()
    fence_match = re.search(r"```(?:json)?\s*\n?(.*?)\n?\s*```", cleaned, re.DOTALL)
    if fence_match:
        cleaned = fence_match.group(1).strip()

    try:
        data = json.loads(cleaned)
    except json.JSONDecodeError:
        logger.warning("Failed to parse classification JSON: %s", raw[:100])
        return None

    # Validate required fields
    if not REQUIRED_FIELDS.issubset(data.keys()):
        missing = REQUIRED_FIELDS - data.keys()
        logger.warning("Missing fields in classification: %s", missing)
        return None

    # Validate destination
    if data["destination"] not in VALID_DESTINATIONS:
        logger.warning("Invalid destination: %s", data["destination"])
        return None

    return RoutingDecision(
        destination=data["destination"],
        content_type=data["content_type"],
        title=data["title"],
        tags=list(data.get("tags", [])),
        processed_content=data["processed_content"],
        notebook_target=data.get("notebook_target", ""),
        timestamp=datetime.now(timezone.utc).isoformat(),
    )


async def classify_message(message: str, client: LLMClient) -> RoutingDecision:
    """Classify a message using the LLM client. Always returns a decision (fallback on failure)."""
    response = await client.complete(CLASSIFICATION_PROMPT, message)

    if response is None:
        logger.warning("All LLM providers failed. Using fallback routing.")
        return _make_fallback(message)

    decision = parse_classification(response.content)
    if decision is None:
        logger.warning("Failed to parse LLM response. Using fallback routing.")
        return _make_fallback(message)

    # Attach provider info
    return RoutingDecision(
        destination=decision.destination,
        content_type=decision.content_type,
        title=decision.title,
        tags=decision.tags,
        processed_content=decision.processed_content,
        notebook_target=decision.notebook_target,
        provider_used=response.provider_used,
        timestamp=decision.timestamp,
    )
