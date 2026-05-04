import discord
from discord import app_commands
from discord.ext import commands
from bot import database as db
from bot.config import GUILD_ID
import logging

log = logging.getLogger(__name__)

GUILD = discord.Object(id=GUILD_ID)


class Audit(commands.Cog):
    """Audit logging -- sends moderation and ticket events to a designated channel."""

    def __init__(self, bot: commands.Bot):
        self.bot = bot

    async def _get_audit_channel(self, guild: discord.Guild) -> discord.TextChannel | None:
        channel_id = await db.get_config("audit_channel_id")
        if not channel_id:
            return None
        return guild.get_channel(int(channel_id))

    async def _log_event(
        self,
        guild: discord.Guild,
        title: str,
        description: str,
        color: discord.Color = discord.Color.blue(),
    ):
        channel = await self._get_audit_channel(guild)
        if not channel:
            return
        embed = discord.Embed(title=title, description=description, color=color)
        embed.set_footer(text=discord.utils.utcnow().strftime("%Y-%m-%d %H:%M:%S UTC"))
        await channel.send(embed=embed)

    # -- Configuration -------------------------------------------------------

    @app_commands.command(
        name="setauditlog",
        description="Set the channel for audit log messages",
    )
    @app_commands.guilds(GUILD)
    @app_commands.describe(channel="Channel for audit logs")
    @app_commands.checks.has_permissions(manage_guild=True)
    async def setauditlog(
        self, interaction: discord.Interaction, channel: discord.TextChannel
    ):
        await db.set_config("audit_channel_id", str(channel.id))
        await interaction.response.send_message(
            f"Audit log channel set to {channel.mention}.", ephemeral=True
        )

    # -- Listeners -----------------------------------------------------------

    @commands.Cog.listener()
    async def on_member_ban(self, guild: discord.Guild, user: discord.User):
        await self._log_event(
            guild,
            "Member Banned",
            f"**{user}** ({user.id}) was banned.",
            discord.Color.red(),
        )

    @commands.Cog.listener()
    async def on_member_unban(self, guild: discord.Guild, user: discord.User):
        await self._log_event(
            guild,
            "Member Unbanned",
            f"**{user}** ({user.id}) was unbanned.",
            discord.Color.green(),
        )

    @commands.Cog.listener()
    async def on_member_remove(self, member: discord.Member):
        await self._log_event(
            member.guild,
            "Member Left / Kicked",
            f"**{member}** ({member.id}) left or was removed.",
            discord.Color.orange(),
        )

    @commands.Cog.listener()
    async def on_member_update(
        self, before: discord.Member, after: discord.Member
    ):
        # Log timeout changes
        if before.timed_out_until != after.timed_out_until:
            if after.timed_out_until:
                await self._log_event(
                    after.guild,
                    "Member Timed Out",
                    f"**{after}** timed out until {discord.utils.format_dt(after.timed_out_until)}",
                    discord.Color.greyple(),
                )
            else:
                await self._log_event(
                    after.guild,
                    "Timeout Removed",
                    f"**{after}** timeout was removed.",
                    discord.Color.green(),
                )

        # Log role changes
        added = set(after.roles) - set(before.roles)
        removed = set(before.roles) - set(after.roles)
        if added:
            roles_str = ", ".join(r.mention for r in added)
            await self._log_event(
                after.guild,
                "Roles Added",
                f"**{after}** gained: {roles_str}",
            )
        if removed:
            roles_str = ", ".join(r.mention for r in removed)
            await self._log_event(
                after.guild,
                "Roles Removed",
                f"**{after}** lost: {roles_str}",
            )


async def setup(bot: commands.Bot):
    await bot.add_cog(Audit(bot))
