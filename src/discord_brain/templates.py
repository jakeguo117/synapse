"""Obsidian markdown templates for each content type."""

from discord_brain.router import RoutingDecision


def _render_frontmatter(decision: RoutingDecision) -> str:
    """Render YAML frontmatter block."""
    lines = [
        "---",
        f"title: {decision.title}",
        f"date: {decision.timestamp}",
        "tags:",
    ]
    # Always include source tag
    all_tags = ["discord-brain", decision.content_type] + list(decision.tags)
    # Deduplicate while preserving order
    seen: set[str] = set()
    for tag in all_tags:
        if tag and tag not in seen:
            lines.append(f"  - {tag}")
            seen.add(tag)
    lines.append("source: discord-brain")
    lines.append("---")
    return "\n".join(lines)


def render_note(decision: RoutingDecision) -> str:
    """Render a full Obsidian note from a routing decision."""
    frontmatter = _render_frontmatter(decision)
    body = decision.processed_content

    return f"{frontmatter}\n\n{body}\n"
