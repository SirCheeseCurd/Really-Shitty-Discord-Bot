import discord
from discord import app_commands
from discord.ext import commands
from shared.config import GUILD_ID
import logging

log = logging.getLogger(__name__)

GUILD = discord.Object(id=GUILD_ID)


class Roles(commands.Cog):
    """Role management commands with safety checks."""

    def __init__(self, bot: commands.Bot):
        self.bot = bot

    def _can_manage_role(
        self, interaction: discord.Interaction, role: discord.Role
    ) -> str | None:
        """Return error message if role can't be managed, else None."""
        actor = interaction.user

        if role.is_default():
            return "Cannot manage the @everyone role."
        if role.managed:
            return "That role is managed by an integration and cannot be assigned manually."
        if role >= actor.top_role and actor.id != interaction.guild.owner_id:
            return "That role is equal to or higher than your top role."
        if role >= interaction.guild.me.top_role:
            return "My role is not high enough to manage that role."
        return None

    @app_commands.command(name="addrole", description="Add a role to a user")
    @app_commands.guilds(GUILD)
    @app_commands.describe(user="User to add the role to", role="Role to add")
    @app_commands.checks.has_permissions(manage_roles=True)
    async def addrole(
        self,
        interaction: discord.Interaction,
        user: discord.Member,
        role: discord.Role,
    ):
        err = self._can_manage_role(interaction, role)
        if err:
            return await interaction.response.send_message(err, ephemeral=True)

        if role in user.roles:
            return await interaction.response.send_message(
                f"{user.mention} already has {role.mention}.", ephemeral=True
            )

        await user.add_roles(role, reason=f"Added by {interaction.user}")
        await interaction.response.send_message(
            f"Added {role.mention} to {user.mention}.", ephemeral=True
        )
        log.info("Added role %s to %s (%d)", role.name, user, user.id)

    @app_commands.command(name="removerole", description="Remove a role from a user")
    @app_commands.guilds(GUILD)
    @app_commands.describe(user="User to remove the role from", role="Role to remove")
    @app_commands.checks.has_permissions(manage_roles=True)
    async def removerole(
        self,
        interaction: discord.Interaction,
        user: discord.Member,
        role: discord.Role,
    ):
        err = self._can_manage_role(interaction, role)
        if err:
            return await interaction.response.send_message(err, ephemeral=True)

        if role not in user.roles:
            return await interaction.response.send_message(
                f"{user.mention} doesn't have {role.mention}.", ephemeral=True
            )

        await user.remove_roles(role, reason=f"Removed by {interaction.user}")
        await interaction.response.send_message(
            f"Removed {role.mention} from {user.mention}.", ephemeral=True
        )
        log.info("Removed role %s from %s (%d)", role.name, user, user.id)


async def setup(bot: commands.Bot):
    await bot.add_cog(Roles(bot))
