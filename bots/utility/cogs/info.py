import logging
from datetime import timezone

import discord
from discord import app_commands
from discord.ext import commands

from shared.config import GUILD_ID

log = logging.getLogger(__name__)

GUILD = discord.Object(id=GUILD_ID)


class Info(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @app_commands.command(name="serverinfo", description="Show server statistics")
    @app_commands.guilds(GUILD)
    async def serverinfo(self, interaction: discord.Interaction):
        guild = interaction.guild
        text_channels = len(guild.text_channels)
        voice_channels = len(guild.voice_channels)
        categories = len(guild.categories)
        created = discord.utils.format_dt(guild.created_at, style="R")

        embed = discord.Embed(title=guild.name, color=discord.Color.blurple())
        if guild.icon:
            embed.set_thumbnail(url=guild.icon.url)

        embed.add_field(name="Owner", value=str(guild.owner), inline=True)
        embed.add_field(name="Members", value=str(guild.member_count), inline=True)
        embed.add_field(name="Roles", value=str(len(guild.roles)), inline=True)
        embed.add_field(
            name="Channels",
            value=f"💬 {text_channels}  🔊 {voice_channels}  📁 {categories}",
            inline=False,
        )
        embed.add_field(name="Boost Level", value=str(guild.premium_tier), inline=True)
        embed.add_field(name="Boosts", value=str(guild.premium_subscription_count), inline=True)
        embed.add_field(name="Created", value=created, inline=True)
        embed.set_footer(text=f"ID: {guild.id}")

        await interaction.response.send_message(embed=embed)

    @app_commands.command(name="userinfo", description="Show user profile information")
    @app_commands.guilds(GUILD)
    @app_commands.describe(user="The user to inspect (defaults to yourself)")
    async def userinfo(self, interaction: discord.Interaction, user: discord.Member = None):
        user = user or interaction.user
        roles = [r.mention for r in user.roles if r != interaction.guild.default_role]

        embed = discord.Embed(title=str(user), color=user.color)
        embed.set_thumbnail(url=user.display_avatar.url)
        embed.add_field(
            name="Joined Server",
            value=discord.utils.format_dt(user.joined_at, style="R") if user.joined_at else "Unknown",
            inline=True,
        )
        embed.add_field(
            name="Account Created",
            value=discord.utils.format_dt(user.created_at, style="R"),
            inline=True,
        )
        embed.add_field(
            name=f"Roles [{len(roles)}]",
            value=", ".join(roles[:20]) if roles else "None",
            inline=False,
        )
        embed.set_footer(text=f"ID: {user.id}")

        await interaction.response.send_message(embed=embed)

    @app_commands.command(name="avatar", description="Show a user's avatar in full size")
    @app_commands.guilds(GUILD)
    @app_commands.describe(user="The user whose avatar to show (defaults to yourself)")
    async def avatar(self, interaction: discord.Interaction, user: discord.Member = None):
        user = user or interaction.user
        embed = discord.Embed(title=f"{user.display_name}'s Avatar", color=user.color)
        embed.set_image(url=user.display_avatar.with_size(1024).url)
        embed.set_footer(text=f"ID: {user.id}")

        await interaction.response.send_message(embed=embed)


async def setup(bot: commands.Bot):
    await bot.add_cog(Info(bot))
