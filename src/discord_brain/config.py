"""Configuration — loads from .env, validates on startup."""

from dataclasses import dataclass
from pathlib import Path

from pydantic_settings import BaseSettings
from pydantic import field_validator


@dataclass(frozen=True)
class LLMProvider:
    """Single LLM provider config."""

    name: str
    base_url: str
    model: str
    api_key: str


# Provider registry — base URLs and default models
PROVIDER_REGISTRY: dict[str, dict[str, str]] = {
    "deepseek": {
        "base_url": "https://api.deepseek.com/v1",
        "model": "deepseek-chat",
    },
    "mimo": {
        "base_url": "https://api.atlascloud.ai/v1",
        "model": "xiaomi/mimo-v2-flash",
    },
    "minimax": {
        "base_url": "https://api.minimax.io/v1",
        "model": "minimax-m2.7",
    },
    "claude": {
        "base_url": "https://api.anthropic.com/v1",
        "model": "claude-haiku-4-5-20251001",
    },
}

# Map provider names to their .env key names
PROVIDER_KEY_MAP: dict[str, str] = {
    "deepseek": "deepseek_api_key",
    "mimo": "mimo_api_key",
    "minimax": "minimax_api_key",
    "claude": "anthropic_api_key",
}

# Obsidian folder routing
CONTENT_TYPE_FOLDERS: dict[str, str] = {
    "thought": "Inbox",
    "journal": "Journal",
    "todo": "Todos",
    "idea": "Ideas",
    "meeting": "Meetings",
    "event": "Inbox",
}

# NLM routing
NLM_TARGETS: dict[str, str] = {
    "library": "nlm_library_notebook_id",
    "lessons": "nlm_lessons_notebook_id",
    "journal": "nlm_journal_notebook_id",
}


class Settings(BaseSettings):
    """App settings loaded from .env file."""

    # Discord
    discord_bot_token: str = ""
    discord_allowed_user_id: str = ""

    # LLM priority
    llm_priority: str = "deepseek,mimo,minimax,claude"

    # API keys
    deepseek_api_key: str = ""
    mimo_api_key: str = ""
    minimax_api_key: str = ""
    anthropic_api_key: str = ""

    # Obsidian
    obsidian_vault_path: str = "/Users/jieguo/Documents/Obsidian Vault"

    # NotebookLM notebook IDs
    nlm_library_notebook_id: str = ""
    nlm_lessons_notebook_id: str = ""
    nlm_journal_notebook_id: str = ""

    # Apple Calendar (iCloud CalDAV)
    icloud_email: str = ""
    icloud_app_password: str = ""
    icloud_calendar_name: str = "Home"

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8"}

    @field_validator("obsidian_vault_path")
    @classmethod
    def validate_vault_path(cls, v: str) -> str:
        path = Path(v)
        if not path.exists():
            raise ValueError(f"Obsidian vault not found at {v}")
        return v

    def get_vault_path(self) -> Path:
        return Path(self.obsidian_vault_path)

    def get_llm_priority_list(self) -> list[str]:
        return [p.strip() for p in self.llm_priority.split(",") if p.strip()]

    def get_available_providers(self) -> list[LLMProvider]:
        """Return LLM providers in priority order, skipping those without API keys."""
        providers = []
        for name in self.get_llm_priority_list():
            if name not in PROVIDER_REGISTRY:
                continue
            key_attr = PROVIDER_KEY_MAP.get(name, "")
            api_key = getattr(self, key_attr, "")
            if not api_key:
                continue
            reg = PROVIDER_REGISTRY[name]
            providers.append(
                LLMProvider(
                    name=name,
                    base_url=reg["base_url"],
                    model=reg["model"],
                    api_key=api_key,
                )
            )
        return providers

    def get_api_key_for(self, provider_name: str) -> str:
        key_attr = PROVIDER_KEY_MAP.get(provider_name, "")
        return getattr(self, key_attr, "")


def load_settings() -> Settings:
    """Load and validate settings from .env."""
    return Settings()
