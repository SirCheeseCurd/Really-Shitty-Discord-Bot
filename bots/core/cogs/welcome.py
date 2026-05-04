import discord
from discord import app_commands
from discord.ext import commands
from shared import database as db
from shared.config import GUILD_ID
import logging

log = logging.getLogger(__name__)

GUILD = discord.Object(id=GUILD_ID)


class Welcome(commands.Cog):
    """Welcome/goodbye messages and channel configuration."""

    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @app_commands.command(
        name="setwelcome",
        description="Set the channel for welcome/goodbye messages",
    )
    @app_commands.guilds(GUILD)
    @app_commands.describe(channel="Channel to send welcome messages in")
    @app_commands.checks.has_permissions(manage_guild=True)
    async def setwelcome(
        self, interaction: discord.Interaction, channel: discord.TextChannel
    ):
        await db.set_config("welcome_channel_id", str(channel.id))
        await interaction.response.send_message(
            f"Welcome channel set to {channel.mention}.", ephemeral=True
        )
        log.info("Welcome channel set to #%s (%d)", channel.name, channel.id)

    @commands.Cog.listener()
    async def on_member_join(self, member: discord.Member):
        channel_id = await db.get_config("welcome_channel_id")
        if not channel_id:
            return

        channel = member.guild.get_channel(int(channel_id))
        if not channel:
            return

        embed = discord.Embed(
            title="Welcome!",
            description=(
                f"Welcome to **{member.guild.name}**, {member.mention}! "
                f"You are member #{member.guild.member_count}."
            ),
            color=discord.Color.green(),
        )
        embed.set_thumbnail(url=member.display_avatar.url)
        await channel.send(embed=embed)

    @commands.Cog.listener()
    async def on_member_remove(self, member: discord.Member):
        channel_id = await db.get_config("welcome_channel_id")
        if not channel_id:
            return

        channel = member.guild.get_channel(int(channel_id))
        if not channel:
            return

        embed = discord.Embed(
            title="Goodbye",
            description=f"**{member.display_name}** has left the server.",
            color=discord.Color.dark_grey(),
        )
        await channel.send(embed=embed)


async def setup(bot: commands.Bot):
    await bot.add_cog(Welcome(bot))
