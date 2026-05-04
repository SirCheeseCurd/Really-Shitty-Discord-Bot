import discord
from discord import app_commands
from discord.ext import commands
from shared.config import GUILD_ID
import logging

log = logging.getLogger(__name__)

GUILD = discord.Object(id=GUILD_ID)


class HotReload(commands.Cog):
    """Hot reload cogs without restarting the bot."""

    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @app_commands.command(name="reload", description="Reload a cog by name (owner only)")
    @app_commands.guilds(GUILD)
    @app_commands.describe(cog="Cog module path, e.g. bots.core.cogs.tickets")
    async def reload_cog(self, interaction: discord.Interaction, cog: str):
        if interaction.user.id != interaction.guild.owner_id:
            return await interaction.response.send_message(
                "Only the server owner can reload cogs.", ephemeral=True
            )

        try:
            await self.bot.reload_extension(cog)
            await interaction.response.send_message(
                f"Reloaded `{cog}` successfully.", ephemeral=True
            )
            log.info("Reloaded cog: %s (by %s)", cog, interaction.user)
        except commands.ExtensionNotLoaded:
            await interaction.response.send_message(
                f"`{cog}` is not loaded. Use /load instead.", ephemeral=True
            )
        except commands.ExtensionNotFound:
            await interaction.response.send_message(
                f"`{cog}` not found.", ephemeral=True
            )
        except Exception as e:
            await interaction.response.send_message(
                f"Failed to reload `{cog}`: {e}", ephemeral=True
            )
            log.exception("Failed to reload cog: %s", cog)

    @app_commands.command(name="load", description="Load a new cog (owner only)")
    @app_commands.guilds(GUILD)
    @app_commands.describe(cog="Cog module path, e.g. bots.core.cogs.tickets")
    async def load_cog(self, interaction: discord.Interaction, cog: str):
        if interaction.user.id != interaction.guild.owner_id:
            return await interaction.response.send_message(
                "Only the server owner can load cogs.", ephemeral=True
            )

        try:
            await self.bot.load_extension(cog)
            await interaction.response.send_message(
                f"Loaded `{cog}` successfully.", ephemeral=True
            )
            log.info("Loaded cog: %s (by %s)", cog, interaction.user)
        except commands.ExtensionAlreadyLoaded:
            await interaction.response.send_message(
                f"`{cog}` is already loaded. Use /reload instead.", ephemeral=True
            )
        except Exception as e:
            await interaction.response.send_message(
                f"Failed to load `{cog}`: {e}", ephemeral=True
            )
            log.exception("Failed to load cog: %s", cog)

    @app_commands.command(name="unload", description="Unload a cog (owner only)")
    @app_commands.guilds(GUILD)
    @app_commands.describe(cog="Cog module path, e.g. bots.core.cogs.tickets")
    async def unload_cog(self, interaction: discord.Interaction, cog: str):
        if interaction.user.id != interaction.guild.owner_id:
            return await interaction.response.send_message(
                "Only the server owner can unload cogs.", ephemeral=True
            )

        try:
            await self.bot.unload_extension(cog)
            await interaction.response.send_message(
                f"Unloaded `{cog}` successfully.", ephemeral=True
            )
            log.info("Unloaded cog: %s (by %s)", cog, interaction.user)
        except commands.ExtensionNotLoaded:
            await interaction.response.send_message(
                f"`{cog}` is not loaded.", ephemeral=True
            )
        except Exception as e:
            await interaction.response.send_message(
                f"Failed to unload `{cog}`: {e}", ephemeral=True
            )

    @app_commands.command(name="cogs", description="List all loaded cogs (owner only)")
    @app_commands.guilds(GUILD)
    async def list_cogs(self, interaction: discord.Interaction):
        if interaction.user.id != interaction.guild.owner_id:
            return await interaction.response.send_message(
                "Only the server owner can view cogs.", ephemeral=True
            )

        loaded = list(self.bot.extensions.keys())
        if not loaded:
            return await interaction.response.send_message("No cogs loaded.", ephemeral=True)

        cog_list = "\n".join(f"- `{c}`" for c in sorted(loaded))
        await interaction.response.send_message(
            f"**Loaded cogs ({len(loaded)}):**\n{cog_list}", ephemeral=True
        )


async def setup(bot: commands.Bot):
    await bot.add_cog(HotReload(bot))
