import logging

import discord
from discord import app_commands
from discord.ext import commands

from shared.config import GUILD_ID

log = logging.getLogger(__name__)
GUILD = discord.Object(id=GUILD_ID)


class Purge(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @app_commands.command(name="purge", description="Bulk delete messages from the channel")
    @app_commands.describe(
        count="Number of messages to delete (max 100)",
        user="Only delete messages from this user",
    )
    @app_commands.guilds(GUILD)
    @app_commands.checks.has_permissions(manage_messages=True)
    async def purge(
        self,
        interaction: discord.Interaction,
        count: app_commands.Range[int, 1, 100],
        user: discord.Member | None = None,
    ):
        await interaction.response.defer(ephemeral=True)

        def check(msg: discord.Message) -> bool:
            if user is not None:
                return msg.author.id == user.id
            return True

        deleted = await interaction.channel.purge(limit=count, check=check)
        target = f" from {user.mention}" if user else ""
        await interaction.followup.send(
            f"🗑️ Deleted **{len(deleted)}** message(s){target}.", ephemeral=True
        )
        log.info(
            "%s purged %d messages in #%s%s",
            interaction.user,
            len(deleted),
            interaction.channel,
            f" (user={user})" if user else "",
        )


async def setup(bot: commands.Bot):
    await bot.add_cog(Purge(bot))
