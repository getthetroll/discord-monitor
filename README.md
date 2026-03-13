# Discord Keyword Monitor Bot

A Discord bot that monitors all server messages for configurable keywords and DMs the server owner when a match is detected.

## Features

- Real-time monitoring of all server messages
- DMs server owner with full context (server, channel, author, message, jump link)
- `/setkeywords word1 word2` — replace keyword list (admin only)
- `/addkeyword word` — add a single keyword (admin only)
- `/status` — view bot status and current keyword list
- Keywords persist in `keywords.json`
- Deduplicates alerts (no spam for same message)

## Setup

### 1. Create a Discord Application

1. Go to [Discord Developer Portal](https://discord.com/developers/applications)
2. Click **New Application** → give it a name
3. Go to **Bot** tab → **Add Bot**
4. Enable **Privileged Gateway Intents**:
   - ✅ Server Members Intent
   - ✅ Message Content Intent
5. Copy the **Bot Token**

### 2. Invite the Bot

Generate an invite URL with these permissions:
- Read Messages/View Channels
- Send Messages
- Read Message History
- Use Slash Commands

OAuth2 URL: `https://discord.com/oauth2/authorize?client_id=YOUR_CLIENT_ID&permissions=68608&scope=bot+applications.commands`

### 3. Install & Run

```bash
pip install -r requirements.txt
cp .env.example .env
# Edit .env with your BOT_TOKEN
python bot.py
```

## Files

- `keywords.json` — list of monitored keywords (auto-created with defaults)

## Usage

```
/status              — show current keywords and bot info
/setkeywords scam hack raid password   — replace all keywords (admin)
/addkeyword phishing                   — add one keyword (admin)
```

## Notes

- Keywords are **case-insensitive** (stored lowercase)
- Only the **server owner** receives DM alerts
- If the owner has DMs disabled, the alert is skipped with a log warning
- The bot ignores its own messages
