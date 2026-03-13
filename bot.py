"""
Discord Keyword Monitor Bot
Watches all messages for keywords and DMs the server owner on match.
"""

import json
import logging
import os
from pathlib import Path

import discord
from discord import app_commands
from discord.ext import commands
from dotenv import load_dotenv

load_dotenv()

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger(__name__)

BOT_TOKEN = os.getenv("BOT_TOKEN")
KEYWORDS_FILE = Path("keywords.json")


def load_keywords() -> list[str]:
    if KEYWORDS_FILE.exists():
        try:
            data = json.loads(KEYWORDS_FILE.read_text())
            return [kw.lower() for kw in data.get("keywords", [])]
        except json.JSONDecodeError:
            return []
    # Default keywords if file doesn't exist
    default = {"keywords": ["alert", "urgent", "help", "scam", "hack"]}
    KEYWORDS_FILE.write_text(json.dumps(default, indent=2))
    return default["keywords"]


def save_keywords(keywords: list[str]) -> None:
    KEYWORDS_FILE.write_text(json.dumps({"keywords": keywords}, indent=2))


# Guild -> keywords cache
keywords_cache: dict[int, list[str]] = {}

# Track matches to avoid duplicate DMs (message_id set)
recent_matches: set[int] = set()
MAX_RECENT = 500


class KeywordBot(commands.Bot):
    def __init__(self):
        intents = discord.Intents.default()
        intents.message_content = True
        intents.guilds = True
        intents.members = True
        super().__init__(command_prefix="!", intents=intents)

    async def setup_hook(self):
        await self.tree.sync()
        logger.info("Slash commands synced.")

    async def on_ready(self):
        logger.info(f"Logged in as {self.user} (ID: {self.user.id})")
        # Load keywords for all guilds
        kws = load_keywords()
        for guild in self.guilds:
            keywords_cache[guild.id] = kws
        logger.info(f"Loaded keywords: {kws}")
        await self.change_presence(
            activity=discord.Activity(
                type=discord.ActivityType.watching,
                name=f"{len(kws)} keywords"
            )
        )

    async def on_message(self, message: discord.Message):
        # Ignore bot messages
        if message.author.bot:
            return

        # Skip DMs (no guild)
        if not message.guild:
            await self.process_commands(message)
            return

        guild_id = message.guild.id
        keywords = keywords_cache.get(guild_id, [])

        content_lower = message.content.lower()
        matched_keywords = [kw for kw in keywords if kw in content_lower]

        if matched_keywords and message.id not in recent_matches:
            recent_matches.add(message.id)
            # Keep cache bounded
            if len(recent_matches) > MAX_RECENT:
                recent_matches.pop()

            # Get server owner
            owner = message.guild.owner
            if owner:
                channel_mention = (
                    f"#{message.channel.name}" if hasattr(message.channel, "name")
                    else "DM"
                )
                embed = discord.Embed(
                    title="🔍 Keyword Match Detected",
                    color=discord.Color.orange(),
                    timestamp=message.created_at,
                )
                embed.add_field(name="Server", value=message.guild.name, inline=True)
                embed.add_field(name="Channel", value=channel_mention, inline=True)
                embed.add_field(
                    name="Author",
                    value=f"{message.author} ({message.author.id})",
                    inline=False,
                )
                embed.add_field(
                    name="Matched Keywords",
                    value=", ".join(f"`{kw}`" for kw in matched_keywords),
                    inline=False,
                )
                embed.add_field(
                    name="Message",
                    value=message.content[:1000] or "(empty)",
                    inline=False,
                )
                if message.jump_url:
                    embed.add_field(name="Jump to Message", value=message.jump_url, inline=False)

                try:
                    await owner.send(embed=embed)
                    logger.info(
                        f"Alerted owner for keyword match in {message.guild.name}"
                        f" | keywords: {matched_keywords}"
                    )
                except discord.Forbidden:
                    logger.warning(f"Cannot DM owner of {message.guild.name}")

        await self.process_commands(message)


bot = KeywordBot()


@bot.tree.command(name="setkeywords", description="Set the monitored keywords (admin only)")
@app_commands.describe(words="Space-separated keywords to monitor")
@app_commands.checks.has_permissions(administrator=True)
async def setkeywords(interaction: discord.Interaction, words: str):
    """Admin-only: replace the keyword list."""
    new_keywords = [w.strip().lower() for w in words.split() if w.strip()]
    if not new_keywords:
        await interaction.response.send_message("❌ No valid keywords provided.", ephemeral=True)
        return

    save_keywords(new_keywords)

    # Update cache for this guild
    keywords_cache[interaction.guild_id] = new_keywords

    # Update bot presence
    await bot.change_presence(
        activity=discord.Activity(
            type=discord.ActivityType.watching,
            name=f"{len(new_keywords)} keywords"
        )
    )

    await interaction.response.send_message(
        f"✅ Keywords updated ({len(new_keywords)} total):\n"
        + ", ".join(f"`{kw}`" for kw in new_keywords),
        ephemeral=True,
    )


@bot.tree.command(name="addkeyword", description="Add a keyword to the monitored list (admin only)")
@app_commands.describe(word="Keyword to add")
@app_commands.checks.has_permissions(administrator=True)
async def addkeyword(interaction: discord.Interaction, word: str):
    """Admin-only: add a single keyword."""
    current = load_keywords()
    word_lower = word.strip().lower()

    if word_lower in current:
        await interaction.response.send_message(
            f"⚠️ `{word_lower}` is already being monitored.", ephemeral=True
        )
        return

    current.append(word_lower)
    save_keywords(current)
    keywords_cache[interaction.guild_id] = current

    await interaction.response.send_message(
        f"✅ Added `{word_lower}` to monitored keywords.", ephemeral=True
    )


@bot.tree.command(name="status", description="Show bot status and current keyword list")
async def status(interaction: discord.Interaction):
    """Show bot status."""
    keywords = keywords_cache.get(interaction.guild_id, load_keywords())
    guild = interaction.guild

    embed = discord.Embed(title="🤖 Keyword Monitor Status", color=discord.Color.blue())
    embed.add_field(name="Bot", value=str(bot.user), inline=True)
    embed.add_field(name="Servers", value=str(len(bot.guilds)), inline=True)
    embed.add_field(name="Latency", value=f"{bot.latency * 1000:.1f}ms", inline=True)
    embed.add_field(
        name=f"Monitored Keywords ({len(keywords)})",
        value=", ".join(f"`{kw}`" for kw in keywords) if keywords else "None",
        inline=False,
    )
    if guild:
        embed.add_field(name="Server Owner", value=str(guild.owner), inline=True)

    await interaction.response.send_message(embed=embed)


@setkeywords.error
@addkeyword.error
async def admin_error(interaction: discord.Interaction, error: app_commands.AppCommandError):
    if isinstance(error, app_commands.MissingPermissions):
        await interaction.response.send_message(
            "❌ You need Administrator permission to use this command.", ephemeral=True
        )


def main():
    if not BOT_TOKEN:
        raise ValueError("BOT_TOKEN not set in environment")
    bot.run(BOT_TOKEN)


if __name__ == "__main__":
    main()
