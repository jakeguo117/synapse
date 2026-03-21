# Synapse

Discord bot that acts as your AI second brain — message it from anywhere and it automatically routes your content to the right place:

- **Quick thoughts, journal, todos** → Obsidian vault (local markdown files, synced via Obsidian Sync)
- **Research, articles, structured knowledge** → NotebookLM (via API)

## How it works

```
You (Discord DM)
    │
    ▼
Smart Router (cost-based LLM selection)
    │  DeepSeek → Mimo → Minimax → Claude
    │
    ├── Obsidian vault (thoughts, journal, todos, ideas)
    └── NotebookLM (articles, research, lessons)
```

The bot classifies each message using the cheapest available LLM provider, then writes to the right destination. If all LLMs fail, content defaults to Obsidian Inbox — nothing is ever lost.

## Setup

### 1. Create a Discord bot

1. Go to https://discord.com/developers/applications
2. Click **New Application** → name it **"Synapse"**
3. Go to **Bot** tab → click **Reset Token** → copy the token
4. Enable **Message Content Intent** under Privileged Gateway Intents
5. Go to **OAuth2 → URL Generator** → select `bot` scope + `Send Messages` permission
6. Open the generated URL → add the bot to a private server

### 2. Configure

```bash
cd ~/Desktop/discord-brain
cp .env.example .env
```

Edit `.env` with your Discord bot token and at least one LLM API key:

```
DISCORD_BOT_TOKEN=your-bot-token
DISCORD_ALLOWED_USER_ID=your-discord-user-id
DEEPSEEK_API_KEY=your-deepseek-key
OBSIDIAN_VAULT_PATH=/path/to/your/vault
```

### 3. Install and run

```bash
bash scripts/install.sh
```

The bot auto-starts on login via launchd. DM it on Discord to start routing.

## Commands

Plain messages are auto-classified by the AI. Use these prefixes to override:

| Command | Effect |
|---|---|
| `!obsidian <text>` | Force to Obsidian Inbox |
| `!todo <text>` | Create todo in Obsidian |
| `!journal <text>` | Create journal entry |
| `!nlm <text>` | Force to NotebookLM |
| `!url <link>` | Add URL to NotebookLM |
| `!status` | Show bot health |

## LLM Providers

Synapse tries providers in priority order (configurable in `.env`):

| Provider | Model | Cost (per 1M tokens) | Endpoint |
|---|---|---|---|
| DeepSeek | deepseek-chat | $0.28 in / $0.42 out | Native OpenAI-compatible |
| Xiaomi Mimo | mimo-v2-flash | $0.10 in / $0.30 out | Via Atlas Cloud |
| Minimax | minimax-m2.7 | $0.30 in / $1.20 out | Native OpenAI-compatible |
| Claude | haiku-4.5 | $0.80 in / $4.00 out | Anthropic API |

Only configure the providers you want to use. The bot skips any without an API key.

## Stack

- Python 3.12, discord.py
- OpenAI SDK (unified client for all LLM providers)
- notebooklm-tools (NotebookLM API)
- pydantic-settings (config)
- launchd (macOS persistence)

## Testing

```bash
PYTHONPATH=src pytest tests/ -v
```

## License

MIT
