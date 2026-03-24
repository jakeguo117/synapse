"""Discord Brain bot — routes messages to Obsidian or NotebookLM."""

import logging
import os
import sys
from pathlib import Path

import discord
from dotenv import load_dotenv

from discord_brain.config import NLM_TARGETS, Settings, load_settings
from discord_brain.llm_client import LLMClient
from discord_brain.calendar import CalendarError, create_event
from discord_brain.nlm import (
    NLMError,
    add_text_to_notebook,
    add_url_to_notebook,
    create_note_in_notebook,
)
from discord_brain.obsidian import write_note
from discord_brain.router import RoutingDecision, classify_message

# Load .env from project root
load_dotenv(Path(__file__).resolve().parent.parent.parent / ".env")

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)],
)
logger = logging.getLogger(__name__)


class BrainBot(discord.Client):
    """Discord bot that classifies messages and routes to Obsidian or NotebookLM."""

    def __init__(self, settings: Settings) -> None:
        intents = discord.Intents.default()
        intents.message_content = True
        super().__init__(intents=intents)

        self._settings = settings
        self._llm_client = LLMClient(settings.get_available_providers())
        self._vault_path = settings.get_vault_path()
        self._allowed_user_id = settings.discord_allowed_user_id

    async def on_ready(self) -> None:
        providers = [p.name for p in self._settings.get_available_providers()]
        logger.info("Bot ready as %s", self.user)
        logger.info("LLM providers: %s", " → ".join(providers))
        logger.info("Vault: %s", self._vault_path)

    async def on_message(self, message: discord.Message) -> None:
        # Ignore own messages
        if message.author == self.user:
            return

        # Security: only respond to allowed user
        if str(message.author.id) != self._allowed_user_id:
            return

        # Only respond to DMs
        if not isinstance(message.channel, discord.DMChannel):
            return

        text = message.content.strip()
        if not text:
            return

        # Check for command overrides
        if text.startswith("!"):
            await self._handle_command(message, text)
            return

        # Auto-route via LLM classification
        await self._handle_auto_route(message, text)

    async def _handle_command(self, message: discord.Message, text: str) -> None:
        """Handle ! prefix commands for manual routing."""
        parts = text.split(maxsplit=1)
        command = parts[0].lower()
        content = parts[1] if len(parts) > 1 else ""

        if not content and command != "!status":
            await message.reply("Need some content after the command.")
            return

        try:
            if command == "!obsidian":
                decision = RoutingDecision(
                    destination="obsidian",
                    content_type="thought",
                    title=content[:60],
                    tags=["manual"],
                    processed_content=content,
                    notebook_target="",
                    provider_used="manual",
                )
                filepath = write_note(decision, self._vault_path)
                await message.reply(f"Saved to Obsidian Inbox\n`{filepath.name}`")

            elif command == "!todo":
                decision = RoutingDecision(
                    destination="obsidian",
                    content_type="todo",
                    title=content[:60],
                    tags=["manual"],
                    processed_content=f"- [ ] {content}",
                    notebook_target="",
                    provider_used="manual",
                )
                filepath = write_note(decision, self._vault_path)
                await message.reply(f"Todo added to Obsidian\n`{filepath.name}`")

            elif command == "!journal":
                decision = RoutingDecision(
                    destination="obsidian",
                    content_type="journal",
                    title=content[:60],
                    tags=["manual"],
                    processed_content=content,
                    notebook_target="",
                    provider_used="manual",
                )
                filepath = write_note(decision, self._vault_path)
                await message.reply(f"Journal entry saved\n`{filepath.name}`")

            elif command == "!nlm":
                notebook_id = self._settings.nlm_library_notebook_id
                if not notebook_id:
                    await message.reply("NotebookLM library notebook ID not configured in .env")
                    return
                add_text_to_notebook(content, content[:60], notebook_id)
                await message.reply(f"Added to NotebookLM Content Library")

            elif command == "!url":
                notebook_id = self._settings.nlm_library_notebook_id
                if not notebook_id:
                    await message.reply("NotebookLM library notebook ID not configured in .env")
                    return
                add_url_to_notebook(content.strip(), notebook_id)
                await message.reply(f"URL added to NotebookLM Content Library")

            elif command == "!calendar":
                async with message.channel.typing():
                    decision = await classify_message(content, self._llm_client)
                # Force destination to calendar
                decision = RoutingDecision(
                    destination="calendar",
                    content_type="event",
                    title=decision.title,
                    tags=decision.tags,
                    processed_content=decision.processed_content,
                    notebook_target="",
                    provider_used=decision.provider_used,
                    timestamp=decision.timestamp,
                )
                await self._route_to_calendar(message, decision)

            elif command == "!status":
                await self._send_status(message)

            else:
                await message.reply(
                    "Unknown command. Available: `!obsidian`, `!todo`, `!journal`, `!nlm`, `!url`, `!calendar`, `!status`"
                )

        except NLMError as e:
            await message.reply(f"NotebookLM error: {e}")
        except Exception as e:
            logger.exception("Command failed: %s", command)
            await message.reply(f"Error: {e}")

    async def _handle_auto_route(self, message: discord.Message, text: str) -> None:
        """Classify message with LLM and route to the right destination."""
        # Show typing indicator while classifying
        async with message.channel.typing():
            decision = await classify_message(text, self._llm_client)

        try:
            if decision.destination == "obsidian":
                filepath = write_note(decision, self._vault_path)
                await message.reply(
                    f"**{decision.content_type.title()}** → Obsidian `{filepath.parent.name}/`\n"
                    f"`{filepath.name}`\n"
                    f"_{decision.provider_used}_"
                )

            elif decision.destination == "notebooklm":
                notebook_key = NLM_TARGETS.get(decision.notebook_target, "nlm_library_notebook_id")
                notebook_id = getattr(self._settings, notebook_key, "")
                if not notebook_id:
                    # Fallback: save to Obsidian if NLM not configured
                    filepath = write_note(decision, self._vault_path)
                    await message.reply(
                        f"NotebookLM not configured — saved to Obsidian instead\n"
                        f"`{filepath.name}`"
                    )
                    return

                # URL detection: if content looks like a URL, add as URL source
                content = decision.processed_content.strip()
                if content.startswith("http://") or content.startswith("https://"):
                    add_url_to_notebook(content, notebook_id)
                    await message.reply(
                        f"**{decision.content_type.title()}** → NotebookLM `{decision.notebook_target}`\n"
                        f"URL source added\n"
                        f"_{decision.provider_used}_"
                    )
                else:
                    add_text_to_notebook(content, decision.title, notebook_id)
                    await message.reply(
                        f"**{decision.content_type.title()}** → NotebookLM `{decision.notebook_target}`\n"
                        f"\"{decision.title}\"\n"
                        f"_{decision.provider_used}_"
                    )

            elif decision.destination == "calendar":
                await self._route_to_calendar(message, decision)

        except NLMError as e:
            # NLM auth expired — notify user and fallback to Obsidian
            filepath = write_note(decision, self._vault_path)
            await message.reply(
                f"NotebookLM error: {e}\n"
                f"Saved to Obsidian instead: `{filepath.name}`"
            )
        except CalendarError as e:
            filepath = write_note(decision, self._vault_path)
            await message.reply(
                f"Calendar error: {e}\n"
                f"Saved to Obsidian instead: `{filepath.name}`"
            )
        except Exception as e:
            logger.exception("Routing failed for: %s", text[:50])
            await message.reply(f"Error processing message: {e}")

    async def _route_to_calendar(self, message: discord.Message, decision: RoutingDecision) -> None:
        """Route a decision to Apple Calendar, with Obsidian fallback."""
        if not self._settings.icloud_email or not self._settings.icloud_app_password:
            filepath = write_note(decision, self._vault_path)
            await message.reply(
                f"Calendar not configured — saved to Obsidian instead\n"
                f"`{filepath.name}`"
            )
            return

        details = create_event(
            decision,
            self._settings.icloud_email,
            self._settings.icloud_app_password,
            self._settings.icloud_calendar_name,
        )
        location_line = f"Location: {details.location}\n" if details.location else ""
        await message.reply(
            f"**Event** → Apple Calendar\n"
            f"{details.summary}\n"
            f"{details.start.strftime('%b %d, %Y %I:%M %p')} – "
            f"{details.end.strftime('%I:%M %p')}\n"
            f"{location_line}"
            f"_{decision.provider_used}_"
        )

    async def _send_status(self, message: discord.Message) -> None:
        """Send bot health status."""
        providers = self._settings.get_available_providers()
        provider_list = ", ".join(p.name for p in providers) or "None configured"

        nlm_status = "Configured" if self._settings.nlm_library_notebook_id else "Not configured"
        cal_status = "Configured" if self._settings.icloud_email else "Not configured"
        vault_exists = self._vault_path.exists()

        await message.reply(
            f"**Discord Brain Status**\n"
            f"LLM providers: {provider_list}\n"
            f"Obsidian vault: {'OK' if vault_exists else 'NOT FOUND'} (`{self._vault_path}`)\n"
            f"NotebookLM: {nlm_status}\n"
            f"Apple Calendar: {cal_status}"
        )


def main() -> None:
    """Entry point."""
    settings = load_settings()

    if not settings.discord_bot_token:
        logger.error("DISCORD_BOT_TOKEN not set in .env")
        sys.exit(1)

    if not settings.discord_allowed_user_id:
        logger.warning("DISCORD_ALLOWED_USER_ID not set — bot will ignore all messages")

    providers = settings.get_available_providers()
    if not providers:
        logger.error("No LLM providers configured. Set at least one API key in .env")
        sys.exit(1)

    bot = BrainBot(settings)
    bot.run(settings.discord_bot_token, log_handler=None)


if __name__ == "__main__":
    main()
