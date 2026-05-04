import logging
import random
import time

import discord
from discord import app_commands
from discord.ext import commands

from shared import database as db
from shared.config import GUILD_ID

log = logging.getLogger(__name__)
GUILD = discord.Object(id=GUILD_ID)

# user_id -> last XP award timestamp
_cooldowns: dict[int, float] = {}
COOLDOWN_SECONDS = 60
XP_MIN, XP_MAX = 5, 15


class XP(commands.Cog):
    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot

    @commands.Cog.listener()
    async def on_message(self, message: discord.Message) -> None:
        if message.author.bot or message.guild is None:
            return
        # Skip command invocations
        ctx = await self.bot.get_context(message)
        if ctx.valid:
            return

        now = time.time()
        last = _cooldowns.get(message.author.id, 0.0)
        if now - last < COOLDOWN_SECONDS:
            return
        _cooldowns[message.author.id] = now

        amount = random.randint(XP_MIN, XP_MAX)
        new_xp, new_level = await db.add_xp(message.author.id, amount)
        old_level = (new_xp - amount) // 100

        if new_level > old_level:
            log.info("User %s leveled up to %d", message.author, new_level)
            await message.channel.send(
                f"🎉 {message.author.mention} leveled up to **level {new_level}**!"
            )

    @app_commands.command(name="rank", description="Show your XP, level, and rank position")
    @app_commands.guilds(GUILD)
    async def rank(self, interaction: discord.Interaction) -> None:
        data = await db.get_user_xp(interaction.user.id)
        if data is None:
            await interaction.response.send_message("You have no XP yet! Start chatting to earn some.", ephemeral=True)
            return

        # Determine rank position
        leaderboard = await db.get_leaderboard(limit=9999)
        position = next(
            (i + 1 for i, entry in enumerate(leaderboard) if entry["user_id"] == interaction.user.id),
            None,
        )

        embed = discord.Embed(title="Your Rank", color=discord.Color.blue())
        embed.set_author(name=str(interaction.user), icon_url=interaction.user.display_avatar.url)
        embed.add_field(name="XP", value=str(data["xp"]), inline=True)
        embed.add_field(name="Level", value=str(data["level"]), inline=True)
        embed.add_field(name="Rank", value=f"#{position}" if position else "N/A", inline=True)
        await interaction.response.send_message(embed=embed)

    @app_commands.command(name="setxp", description="Manually set a user's XP (admin)")
    @app_commands.describe(member="Target user", amount="XP amount to set")
    @app_commands.checks.has_permissions(administrator=True)
    @app_commands.guilds(GUILD)
    async def setxp(self, interaction: discord.Interaction, member: discord.Member, amount: int) -> None:
        # Get current XP so we can compute the delta
        current = await db.get_user_xp(member.id)
        current_xp = current["xp"] if current else 0
        delta = amount - current_xp

        await db.add_xp(member.id, delta)
        log.info("Admin %s set XP for %s to %d", interaction.user, member, amount)
        await interaction.response.send_message(
            f"✅ Set {member.mention}'s XP to **{amount}** (level {amount // 100})."
        )


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(XP(bot))
