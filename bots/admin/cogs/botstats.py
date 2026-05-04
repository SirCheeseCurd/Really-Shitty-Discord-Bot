import logging
import platform
import time

import discord
from discord import app_commands
from discord.ext import commands

from shared.config import GUILD_ID

log = logging.getLogger(__name__)
GUILD = discord.Object(id=GUILD_ID)


class BotStats(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot
        self._start_time = time.monotonic()

    @app_commands.command(name="botstats", description="Show bot statistics")
    @app_commands.guilds(GUILD)
    async def botstats(self, interaction: discord.Interaction):
        uptime_secs = int(time.monotonic() - self._start_time)
        hours, remainder = divmod(uptime_secs, 3600)
        minutes, seconds = divmod(remainder, 60)
        uptime_str = f"{hours}h {minutes}m {seconds}s"

        total_members = sum(g.member_count or 0 for g in self.bot.guilds)

        embed = discord.Embed(title="📊 Bot Statistics", color=discord.Color.blurple())
        embed.add_field(name="Uptime", value=uptime_str, inline=True)
        embed.add_field(name="Guilds", value=str(len(self.bot.guilds)), inline=True)
        embed.add_field(name="Members", value=str(total_members), inline=True)
        embed.add_field(name="Latency", value=f"{self.bot.latency * 1000:.0f}ms", inline=True)
        embed.add_field(name="Python", value=platform.python_version(), inline=True)
        embed.add_field(name="discord.py", value=discord.__version__, inline=True)

        await interaction.response.send_message(embed=embed)

    @app_commands.command(name="ping", description="Check bot latency")
    @app_commands.guilds(GUILD)
    async def ping(self, interaction: discord.Interaction):
        await interaction.response.send_message(
            f"🏓 Pong! Latency: **{self.bot.latency * 1000:.0f}ms**"
        )


async def setup(bot: commands.Bot):
    await bot.add_cog(BotStats(bot))
