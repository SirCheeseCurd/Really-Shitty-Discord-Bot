import discord
from discord import app_commands
from discord.ext import commands
from bot import database as db
from bot.config import GUILD_ID
import datetime
import logging

log = logging.getLogger(__name__)

GUILD = discord.Object(id=GUILD_ID)


def _hierarchy_check(
    interaction: discord.Interaction, target: discord.Member
) -> str | None:
    """Return an error message if the action is not allowed, else None."""
    actor = interaction.user

    if target.id == actor.id:
        return "You cannot moderate yourself."
    if target.id == interaction.guild.owner_id:
        return "You cannot moderate the server owner."
    if target.top_role >= actor.top_role:
        return "That user has a role equal to or higher than yours."
    if target.top_role >= interaction.guild.me.top_role:
        return "My role is not high enough to moderate that user."
    return None


class Moderation(commands.Cog):
    """Moderation commands: warn, kick, ban, mute."""

    def __init__(self, bot: commands.Bot):
        self.bot = bot

    # -- /warn ---------------------------------------------------------------

    @app_commands.command(name="warn", description="Warn a user")
    @app_commands.guilds(GUILD)
    @app_commands.describe(user="User to warn", reason="Reason for the warning")
    @app_commands.checks.has_permissions(moderate_members=True)
    async def warn(
        self,
        interaction: discord.Interaction,
        user: discord.Member,
        reason: str = "No reason provided",
    ):
        err = _hierarchy_check(interaction, user)
        if err:
            return await interaction.response.send_message(err, ephemeral=True)

        warn_id = await db.add_warning(user.id, interaction.user.id, reason)
        warnings = await db.get_warnings(user.id)

        embed = discord.Embed(
            title="User Warned",
            color=discord.Color.yellow(),
        )
        embed.add_field(name="User", value=user.mention, inline=True)
        embed.add_field(name="Warned by", value=interaction.user.mention, inline=True)
        embed.add_field(name="Reason", value=reason, inline=False)
        embed.set_footer(text=f"Warning #{warn_id} | Total: {len(warnings)}")

        await interaction.response.send_message(embed=embed)
        log.info("Warned %s (%d) -- reason: %s", user, user.id, reason)

    # -- /warnings -----------------------------------------------------------

    @app_commands.command(name="warnings", description="View warnings for a user")
    @app_commands.guilds(GUILD)
    @app_commands.describe(user="User to check")
    @app_commands.checks.has_permissions(moderate_members=True)
    async def warnings(
        self, interaction: discord.Interaction, user: discord.Member
    ):
        warns = await db.get_warnings(user.id)
        if not warns:
            return await interaction.response.send_message(
                f"{user.mention} has no warnings.", ephemeral=True
            )

        embed = discord.Embed(
            title=f"Warnings for {user.display_name}",
            color=discord.Color.orange(),
        )
        for w in warns[:25]:  # embed field limit
            embed.add_field(
                name=f"#{w['id']} -- {w['created_at'][:16]}",
                value=f"By <@{w['moderator_id']}>: {w['reason'] or 'No reason'}",
                inline=False,
            )
        embed.set_footer(text=f"Total: {len(warns)}")
        await interaction.response.send_message(embed=embed, ephemeral=True)

    # -- /clearwarnings ------------------------------------------------------

    @app_commands.command(
        name="clearwarnings", description="Clear all warnings for a user"
    )
    @app_commands.guilds(GUILD)
    @app_commands.describe(user="User to clear warnings for")
    @app_commands.checks.has_permissions(moderate_members=True)
    async def clearwarnings(
        self, interaction: discord.Interaction, user: discord.Member
    ):
        count = await db.clear_warnings(user.id)
        await interaction.response.send_message(
            f"Cleared {count} warning(s) for {user.mention}.", ephemeral=True
        )
        log.info("Cleared %d warnings for %s (%d)", count, user, user.id)

    # -- /kick ---------------------------------------------------------------

    @app_commands.command(name="kick", description="Kick a user from the server")
    @app_commands.guilds(GUILD)
    @app_commands.describe(user="User to kick", reason="Reason for the kick")
    @app_commands.checks.has_permissions(kick_members=True)
    async def kick(
        self,
        interaction: discord.Interaction,
        user: discord.Member,
        reason: str = "No reason provided",
    ):
        err = _hierarchy_check(interaction, user)
        if err:
            return await interaction.response.send_message(err, ephemeral=True)

        await user.kick(reason=f"{interaction.user}: {reason}")

        embed = discord.Embed(title="User Kicked", color=discord.Color.orange())
        embed.add_field(name="User", value=f"{user} ({user.id})", inline=True)
        embed.add_field(name="By", value=interaction.user.mention, inline=True)
        embed.add_field(name="Reason", value=reason, inline=False)
        await interaction.response.send_message(embed=embed)
        log.info("Kicked %s (%d) -- reason: %s", user, user.id, reason)

    # -- /ban ----------------------------------------------------------------

    @app_commands.command(name="ban", description="Ban a user from the server")
    @app_commands.guilds(GUILD)
    @app_commands.describe(user="User to ban", reason="Reason for the ban")
    @app_commands.checks.has_permissions(ban_members=True)
    async def ban(
        self,
        interaction: discord.Interaction,
        user: discord.Member,
        reason: str = "No reason provided",
    ):
        err = _hierarchy_check(interaction, user)
        if err:
            return await interaction.response.send_message(err, ephemeral=True)

        await user.ban(reason=f"{interaction.user}: {reason}", delete_message_days=0)

        embed = discord.Embed(title="User Banned", color=discord.Color.red())
        embed.add_field(name="User", value=f"{user} ({user.id})", inline=True)
        embed.add_field(name="By", value=interaction.user.mention, inline=True)
        embed.add_field(name="Reason", value=reason, inline=False)
        await interaction.response.send_message(embed=embed)
        log.info("Banned %s (%d) -- reason: %s", user, user.id, reason)

    # -- /mute (timeout) -----------------------------------------------------

    @app_commands.command(
        name="mute", description="Timeout a user (mute)"
    )
    @app_commands.guilds(GUILD)
    @app_commands.describe(
        user="User to mute",
        minutes="Duration in minutes (max 40320 = 28 days)",
        reason="Reason for the mute",
    )
    @app_commands.checks.has_permissions(moderate_members=True)
    async def mute(
        self,
        interaction: discord.Interaction,
        user: discord.Member,
        minutes: int = 10,
        reason: str = "No reason provided",
    ):
        err = _hierarchy_check(interaction, user)
        if err:
            return await interaction.response.send_message(err, ephemeral=True)

        minutes = max(1, min(minutes, 40320))
        duration = datetime.timedelta(minutes=minutes)
        await user.timeout(duration, reason=f"{interaction.user}: {reason}")

        embed = discord.Embed(title="User Muted", color=discord.Color.greyple())
        embed.add_field(name="User", value=user.mention, inline=True)
        embed.add_field(name="Duration", value=f"{minutes} min", inline=True)
        embed.add_field(name="By", value=interaction.user.mention, inline=True)
        embed.add_field(name="Reason", value=reason, inline=False)
        await interaction.response.send_message(embed=embed)
        log.info(
            "Muted %s (%d) for %d min -- reason: %s",
            user,
            user.id,
            minutes,
            reason,
        )

    # -- /unmute -------------------------------------------------------------

    @app_commands.command(name="unmute", description="Remove timeout from a user")
    @app_commands.guilds(GUILD)
    @app_commands.describe(user="User to unmute")
    @app_commands.checks.has_permissions(moderate_members=True)
    async def unmute(
        self, interaction: discord.Interaction, user: discord.Member
    ):
        err = _hierarchy_check(interaction, user)
        if err:
            return await interaction.response.send_message(err, ephemeral=True)

        await user.timeout(None)
        await interaction.response.send_message(
            f"{user.mention} has been unmuted.", ephemeral=True
        )
        log.info("Unmuted %s (%d)", user, user.id)


async def setup(bot: commands.Bot):
    await bot.add_cog(Moderation(bot))
