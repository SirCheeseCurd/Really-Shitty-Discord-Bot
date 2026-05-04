import logging

import discord
from discord import app_commands
from discord.ext import commands

from shared.config import GUILD_ID
from shared import database as db
from shared.validation import truncate, MAX_AFK_LENGTH

log = logging.getLogger(__name__)

GUILD = discord.Object(id=GUILD_ID)


class AFK(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @app_commands.command(name="afk", description="Set yourself as AFK")
    @app_commands.guilds(GUILD)
    @app_commands.describe(message="AFK message to show when you are mentioned")
    async def afk(self, interaction: discord.Interaction, message: str = "AFK"):
        message = truncate(message, MAX_AFK_LENGTH)
        await db.set_afk(interaction.user.id, message)
        await interaction.response.send_message(
            f"💤 {interaction.user.display_name} is now AFK: **{message}**"
        )
        log.info("AFK set for %s: %s", interaction.user, message)

    @commands.Cog.listener()
    async def on_message(self, message: discord.Message):
        if message.author.bot:
            return

        # If the AFK user sends a message, clear their AFK
        afk_msg = await db.get_afk(message.author.id)
        if afk_msg is not None:
            await db.clear_afk(message.author.id)
            try:
                await message.reply(
                    f"👋 Welcome back {message.author.display_name}! Your AFK has been cleared.",
                    delete_after=5,
                )
            except discord.HTTPException:
                pass
            log.info("AFK cleared for %s", message.author)

        # If someone mentions an AFK user, notify the sender
        for mentioned in message.mentions:
            if mentioned.bot:
                continue
            afk_msg = await db.get_afk(mentioned.id)
            if afk_msg is not None:
                try:
                    await message.reply(
                        f"💤 **{mentioned.display_name}** is AFK: {afk_msg}",
                        delete_after=10,
                    )
                except discord.HTTPException:
                    pass


async def setup(bot: commands.Bot):
    await bot.add_cog(AFK(bot))
