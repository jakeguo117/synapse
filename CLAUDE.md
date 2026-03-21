# Discord Brain

## Overview
Discord bot that routes messages to Obsidian (quick thoughts, journal, todos) or NotebookLM (research, articles, structured knowledge). Uses cost-based LLM routing across DeepSeek, Xiaomi Mimo, Minimax, and Claude.

## Stack
- Python 3.12, discord.py (bot), openai SDK (unified LLM client)
- notebooklm_tools (NotebookLM API), pydantic-settings (config)
- launchd (macOS persistence)

## Structure
```
src/discord_brain/
├── main.py           # Discord bot entry point + handlers
├── router.py         # Cost-based LLM classification
├── llm_client.py     # Unified OpenAI-compatible client
├── obsidian.py       # Vault writer (atomic file I/O)
├── nlm.py            # NotebookLM wrapper
├── config.py         # Settings from .env
└── templates.py      # Obsidian markdown templates
```

## Key Patterns
- All LLM providers accessed via OpenAI-compatible SDK (one interface, different base_url)
- Obsidian writes are atomic (write to .tmp, then os.replace)
- Immutable dataclasses for routing decisions and config
- NotebookLM via notebooklm_tools (sync API, globally installed)

## Testing
```bash
cd ~/Desktop/discord-brain
pytest tests/ -v
```

## Running
```bash
cd ~/Desktop/discord-brain
python -m discord_brain.main
```
