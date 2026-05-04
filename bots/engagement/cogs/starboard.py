import logging

import discord
from discord import app_commands
from discord.ext import commands

from shared import database as db
from shared.config import GUILD_ID

log = logging.getLogger(__name__)
GUILD = discord.Object(id=GUILD_ID)

DEFAULT_STAR_EMOJI = "⭐"
DEFAULT_THRESHOLD = 3


class Starboard(commands.Cog):
    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot

    async def _get_star_emoji(self) -> str:
        return await db.get_config("starboard_emoji") or DEFAULT_STAR_EMOJI

    async def _get_threshold(self) -> int:
        val = await db.get_config("starboard_threshold")
        return int(val) if val else DEFAULT_THRESHOLD

    async def _get_starboard_channel(self, guild: discord.Guild) -> discord.TextChannel | None:
        channel_id = await db.get_config("starboard_channel")
        if channel_id is None:
            return None
        channel = guild.get_channel(int(channel_id))
        return channel if isinstance(channel, discord.TextChannel) else None

    @app_commands.command(name="setstarboard", description="Set the starboard channel")
    @app_commands.describe(channel="Channel for starboard posts")
    @app_commands.checks.has_permissions(manage_guild=True)
    @app_commands.guilds(GUILD)
    async def setstarboard(self, interaction: discord.Interaction, channel: discord.TextChannel) -> None:
        await db.set_config("starboard_channel", str(channel.id))
        log.info("Starboard channel set to #%s (%d)", channel.name, channel.id)
        await interaction.response.send_message(
            f"✅ Starboard channel set to {channel.mention}.", ephemeral=True
        )

    @app_commands.command(name="setstarthreshold", description="Set star count threshold")
    @app_commands.describe(threshold="Minimum stars to post on starboard")
    @app_commands.checks.has_permissions(manage_guild=True)
    @app_commands.guilds(GUILD)
    async def setstarthreshold(self, interaction: discord.Interaction, threshold: int) -> None:
        if threshold < 1:
            await interaction.response.send_message("Threshold must be at least 1.", ephemeral=True)
            return
        await db.set_config("starboard_threshold", str(threshold))
        await interaction.response.send_message(
            f"✅ Starboard threshold set to **{threshold}** stars.", ephemeral=True
        )

    def _build_starboard_embed(self, message: discord.Message, star_count: int) -> discord.Embed:
        embed = discord.Embed(
            description=message.content or "*No text content*",
            color=discord.Color.gold(),
            timestamp=message.created_at,
        )
        embed.set_author(name=str(message.author), icon_url=message.author.display_avatar.url)
        embed.add_field(name="Source", value=f"[Jump to message]({message.jump_url})")
        embed.set_footer(text=f"⭐ {star_count}")

        if message.attachments:
            embed.set_image(url=message.attachments[0].url)

        return embed

    @commands.Cog.listener()
    async def on_raw_reaction_add(self, payload: discord.RawReactionActionEvent) -> None:
        if payload.guild_id is None:
            return

        star_emoji = await self._get_star_emoji()
        if str(payload.emoji) != star_emoji:
            return

        guild = self.bot.get_guild(payload.guild_id)
        if guild is None:
            return

        starboard_channel = await self._get_starboard_channel(guild)
        if starboard_channel is None:
            return

        # Fetch the source channel and message
        source_channel = guild.get_channel(payload.channel_id)
        if source_channel is None or not isinstance(source_channel, discord.TextChannel):
            return
        # Ignore reactions on messages already in the starboard channel
        if source_channel.id == starboard_channel.id:
            return

        try:
            message = await source_channel.fetch_message(payload.message_id)
        except discord.NotFound:
            return

        # Count star reactions on the message
        star_count = 0
        for reaction in message.reactions:
            if str(reaction.emoji) == star_emoji:
                star_count = reaction.count
                break

        threshold = await self._get_threshold()
        if star_count < threshold:
            return

        entry = await db.get_starboard_entry(message.id)
        embed = self._build_starboard_embed(message, star_count)

        if entry and entry["starboard_message_id"]:
            # Update existing starboard post
            try:
                sb_msg = await starboard_channel.fetch_message(entry["starboard_message_id"])
                await sb_msg.edit(embed=embed)
            except discord.NotFound:
                pass
            await db.upsert_starboard(message.id, entry["starboard_message_id"], star_count)
        else:
            # Create new starboard post
            sb_msg = await starboard_channel.send(
                content=f"⭐ **{star_count}** | {source_channel.mention}",
                embed=embed,
            )
            await db.upsert_starboard(message.id, sb_msg.id, star_count)
            log.info("New starboard entry for message %d with %d stars", message.id, star_count)


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(Starboard(bot))
