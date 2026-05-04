import logging

import discord
from discord import app_commands
from discord.ext import commands

from shared.config import GUILD_ID

log = logging.getLogger(__name__)

GUILD = discord.Object(id=GUILD_ID)

COLOR_NAMES: dict[str, int] = {
    "red": 0xFF0000,
    "green": 0x00FF00,
    "blue": 0x0000FF,
    "yellow": 0xFFFF00,
    "orange": 0xFF8C00,
    "purple": 0x800080,
    "pink": 0xFF69B4,
    "white": 0xFFFFFF,
    "black": 0x000000,
    "cyan": 0x00FFFF,
    "gold": 0xFFD700,
    "teal": 0x008080,
}


def parse_color(value: str | None) -> discord.Color:
    if not value:
        return discord.Color.blurple()
    lower = value.lower().strip().lstrip("#")
    if lower in COLOR_NAMES:
        return discord.Color(COLOR_NAMES[lower])
    try:
        return discord.Color(int(lower, 16))
    except ValueError:
        return discord.Color.blurple()


class EmbedBuilder(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @app_commands.command(name="embed", description="Build and send a custom embed")
    @app_commands.guilds(GUILD)
    @app_commands.describe(
        title="Embed title",
        description="Embed description",
        color="Hex color (e.g. ff0000) or name (red, blue, green …)",
        image_url="URL of an image to include",
        footer="Footer text",
    )
    async def embed(
        self,
        interaction: discord.Interaction,
        title: str,
        description: str = None,
        color: str = None,
        image_url: str = None,
        footer: str = None,
    ):
        em = discord.Embed(title=title, color=parse_color(color))
        if description:
            em.description = description
        if image_url:
            em.set_image(url=image_url)
        if footer:
            em.set_footer(text=footer)
        em.set_author(
            name=interaction.user.display_name,
            icon_url=interaction.user.display_avatar.url,
        )

        await interaction.response.send_message(embed=em)
        log.info("Embed sent by %s: %s", interaction.user, title)


async def setup(bot: commands.Bot):
    await bot.add_cog(EmbedBuilder(bot))
