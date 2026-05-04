import logging

import discord
from discord import app_commands
from discord.ext import commands

from shared import database as db
from shared.config import GUILD_ID

log = logging.getLogger(__name__)
GUILD = discord.Object(id=GUILD_ID)


class ReactionRoles(commands.Cog):
    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot

    @app_commands.command(
        name="reactionrole",
        description="Link an emoji on a message to a role",
    )
    @app_commands.describe(
        message_id="ID of the target message",
        emoji="Emoji to react with",
        role="Role to assign",
    )
    @app_commands.checks.has_permissions(manage_roles=True)
    @app_commands.guilds(GUILD)
    async def reactionrole(
        self,
        interaction: discord.Interaction,
        message_id: str,
        emoji: str,
        role: discord.Role,
    ) -> None:
        msg_id = int(message_id)
        await db.add_reaction_role(msg_id, emoji, role.id)
        log.info("Reaction role set: message=%s emoji=%s role=%s", msg_id, emoji, role)
        await interaction.response.send_message(
            f"✅ Reacting with {emoji} on message `{msg_id}` will assign {role.mention}.",
            ephemeral=True,
        )

    @commands.Cog.listener()
    async def on_raw_reaction_add(self, payload: discord.RawReactionActionEvent) -> None:
        if payload.guild_id is None or payload.member is None or payload.member.bot:
            return

        emoji = str(payload.emoji)
        role_id = await db.get_reaction_role(payload.message_id, emoji)
        if role_id is None:
            return

        guild = self.bot.get_guild(payload.guild_id)
        if guild is None:
            return

        role = guild.get_role(role_id)
        if role is None:
            log.warning("Role %d not found in guild %d", role_id, payload.guild_id)
            return

        try:
            await payload.member.add_roles(role, reason="Reaction role")
            log.info("Added role %s to %s via reaction", role, payload.member)
        except discord.Forbidden:
            log.warning("Missing permissions to add role %s to %s", role, payload.member)

    @commands.Cog.listener()
    async def on_raw_reaction_remove(self, payload: discord.RawReactionActionEvent) -> None:
        if payload.guild_id is None:
            return

        emoji = str(payload.emoji)
        role_id = await db.get_reaction_role(payload.message_id, emoji)
        if role_id is None:
            return

        guild = self.bot.get_guild(payload.guild_id)
        if guild is None:
            return

        member = guild.get_member(payload.user_id)
        if member is None or member.bot:
            return

        role = guild.get_role(role_id)
        if role is None:
            return

        try:
            await member.remove_roles(role, reason="Reaction role removed")
            log.info("Removed role %s from %s via reaction", role, member)
        except discord.Forbidden:
            log.warning("Missing permissions to remove role %s from %s", role, member)


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(ReactionRoles(bot))
