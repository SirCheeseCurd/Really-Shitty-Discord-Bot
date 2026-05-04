import logging

import discord
from discord import app_commands
from discord.ext import commands

from shared.config import GUILD_ID

log = logging.getLogger(__name__)
GUILD = discord.Object(id=GUILD_ID)


class Slowmode(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @app_commands.command(name="slowmode", description="Set slowmode delay for a channel")
    @app_commands.describe(
        seconds="Slowmode delay in seconds (0 to disable)",
        channel="Target channel (defaults to current)",
    )
    @app_commands.guilds(GUILD)
    @app_commands.checks.has_permissions(manage_channels=True)
    async def slowmode(
        self,
        interaction: discord.Interaction,
        seconds: app_commands.Range[int, 0, 21600],
        channel: discord.TextChannel | None = None,
    ):
        target = channel or interaction.channel
        await target.edit(slowmode_delay=seconds)

        if seconds == 0:
            msg = f"⏱️ Slowmode disabled in {target.mention}."
        else:
            msg = f"⏱️ Slowmode set to **{seconds}s** in {target.mention}."

        await interaction.response.send_message(msg, ephemeral=True)
        log.info("%s set slowmode to %ds in #%s", interaction.user, seconds, target)


async def setup(bot: commands.Bot):
    await bot.add_cog(Slowmode(bot))
