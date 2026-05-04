import logging
import re
from collections import defaultdict, deque
from datetime import datetime, timezone

import discord
from discord import app_commands
from discord.ext import commands

from shared.config import GUILD_ID
from shared import database as db

log = logging.getLogger(__name__)
GUILD = discord.Object(id=GUILD_ID)

URL_PATTERN = re.compile(r"https?://\S+", re.IGNORECASE)

SPAM_THRESHOLD = 5
SPAM_WINDOW = 10.0  # seconds


class AutoMod(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot
        # user_id -> deque of message timestamps
        self._spam_cache: dict[int, deque[float]] = defaultdict(lambda: deque(maxlen=SPAM_THRESHOLD + 1))

    # --- helpers ---

    async def _is_enabled(self, feature: str) -> bool:
        val = await db.get_config(f"automod_{feature}")
        return val == "on"

    # --- slash command group ---

    automod_group = app_commands.Group(
        name="automod",
        description="Auto-moderation settings",
        guild_ids=[GUILD_ID],
    )

    @automod_group.command(name="links", description="Toggle link filtering")
    @app_commands.describe(toggle="on or off")
    @app_commands.choices(toggle=[
        app_commands.Choice(name="on", value="on"),
        app_commands.Choice(name="off", value="off"),
    ])
    @app_commands.checks.has_permissions(manage_messages=True)
    async def automod_links(self, interaction: discord.Interaction, toggle: app_commands.Choice[str]):
        await db.set_config("automod_links", toggle.value)
        state = "enabled" if toggle.value == "on" else "disabled"
        await interaction.response.send_message(f"🔗 Link filtering **{state}**.", ephemeral=True)
        log.info("%s set automod links to %s", interaction.user, toggle.value)

    @automod_group.command(name="spam", description="Toggle spam detection")
    @app_commands.describe(toggle="on or off")
    @app_commands.choices(toggle=[
        app_commands.Choice(name="on", value="on"),
        app_commands.Choice(name="off", value="off"),
    ])
    @app_commands.checks.has_permissions(manage_messages=True)
    async def automod_spam(self, interaction: discord.Interaction, toggle: app_commands.Choice[str]):
        await db.set_config("automod_spam", toggle.value)
        state = "enabled" if toggle.value == "on" else "disabled"
        await interaction.response.send_message(f"🛡️ Spam detection **{state}**.", ephemeral=True)
        log.info("%s set automod spam to %s", interaction.user, toggle.value)

    @automod_group.command(name="caps", description="Toggle excessive caps filtering")
    @app_commands.describe(toggle="on or off")
    @app_commands.choices(toggle=[
        app_commands.Choice(name="on", value="on"),
        app_commands.Choice(name="off", value="off"),
    ])
    @app_commands.checks.has_permissions(manage_messages=True)
    async def automod_caps(self, interaction: discord.Interaction, toggle: app_commands.Choice[str]):
        await db.set_config("automod_caps", toggle.value)
        state = "enabled" if toggle.value == "on" else "disabled"
        await interaction.response.send_message(f"🔠 Caps filtering **{state}**.", ephemeral=True)
        log.info("%s set automod caps to %s", interaction.user, toggle.value)

    # --- on_message listener ---

    @commands.Cog.listener()
    async def on_message(self, message: discord.Message):
        if message.author.bot or message.guild is None:
            return

        # Link filter
        if await self._is_enabled("links"):
            if URL_PATTERN.search(message.content):
                await message.delete()
                await message.channel.send(
                    f"{message.author.mention}, links are not allowed here.",
                    delete_after=5,
                )
                log.info("Deleted link from %s in #%s", message.author, message.channel)
                return

        # Spam detection
        if await self._is_enabled("spam"):
            now = datetime.now(timezone.utc).timestamp()
            q = self._spam_cache[message.author.id]
            q.append(now)
            if len(q) >= SPAM_THRESHOLD:
                window_start = q[-SPAM_THRESHOLD]
                if now - window_start <= SPAM_WINDOW:
                    await message.delete()
                    await message.channel.send(
                        f"{message.author.mention}, slow down! You're sending messages too fast.",
                        delete_after=5,
                    )
                    log.info("Spam detected from %s in #%s", message.author, message.channel)
                    return

        # Caps filter
        if await self._is_enabled("caps"):
            text = message.content
            alpha_chars = [c for c in text if c.isalpha()]
            if len(alpha_chars) > 10:
                upper_ratio = sum(1 for c in alpha_chars if c.isupper()) / len(alpha_chars)
                if upper_ratio > 0.7:
                    await message.delete()
                    await message.channel.send(
                        f"{message.author.mention}, please don't use excessive caps.",
                        delete_after=5,
                    )
                    log.info("Caps violation from %s in #%s", message.author, message.channel)
                    return


async def setup(bot: commands.Bot):
    await bot.add_cog(AutoMod(bot))
