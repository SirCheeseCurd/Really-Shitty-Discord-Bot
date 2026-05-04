import logging

import discord
from discord import app_commands
from discord.ext import commands

from shared import database as db
from shared.config import GUILD_ID

log = logging.getLogger(__name__)
GUILD = discord.Object(id=GUILD_ID)

MEDALS = {1: "🥇", 2: "🥈", 3: "🥉"}


class Leaderboard(commands.Cog):
    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot

    @app_commands.command(name="leaderboard", description="Show top users by XP")
    @app_commands.describe(limit="Number of users to show (default 10, max 25)")
    @app_commands.guilds(GUILD)
    async def leaderboard(self, interaction: discord.Interaction, limit: int = 10) -> None:
        limit = max(1, min(limit, 25))
        rows = await db.get_leaderboard(limit=limit)

        if not rows:
            await interaction.response.send_message("No XP data yet!", ephemeral=True)
            return

        lines: list[str] = []
        for i, entry in enumerate(rows, start=1):
            medal = MEDALS.get(i, f"**{i}.**")
            user = self.bot.get_user(entry["user_id"])
            name = str(user) if user else f"User {entry['user_id']}"
            lines.append(f"{medal} {name} — Level {entry['level']} ({entry['xp']} XP)")

        embed = discord.Embed(
            title="🏆 XP Leaderboard",
            description="\n".join(lines),
            color=discord.Color.gold(),
        )
        embed.set_footer(text=f"Top {limit} users")
        await interaction.response.send_message(embed=embed)


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(Leaderboard(bot))
