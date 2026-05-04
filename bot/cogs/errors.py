import discord
from discord import app_commands
from discord.ext import commands
import logging

log = logging.getLogger(__name__)


class ErrorHandler(commands.Cog):
    """Global error handler for app commands and events."""

    def __init__(self, bot: commands.Bot):
        self.bot = bot
        # Hook into the command tree's error handler
        self.bot.tree.on_error = self.on_app_command_error

    async def on_app_command_error(
        self, interaction: discord.Interaction, error: app_commands.AppCommandError
    ):
        if isinstance(error, app_commands.MissingPermissions):
            msg = "You don't have permission to use this command."
        elif isinstance(error, app_commands.MissingAnyRole):
            msg = "You don't have the required role for this command."
        elif isinstance(error, app_commands.CommandOnCooldown):
            msg = f"Command on cooldown. Try again in {error.retry_after:.0f}s."
        elif isinstance(error, app_commands.CheckFailure):
            msg = "You are not allowed to use this command."
        else:
            msg = "Something went wrong. The error has been logged."
            log.exception(
                "Unhandled error in /%s: %s",
                interaction.command.name if interaction.command else "unknown",
                error,
            )

        try:
            if interaction.response.is_done():
                await interaction.followup.send(msg, ephemeral=True)
            else:
                await interaction.response.send_message(msg, ephemeral=True)
        except discord.HTTPException:
            pass  # interaction expired


async def setup(bot: commands.Bot):
    await bot.add_cog(ErrorHandler(bot))
