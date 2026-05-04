import sys
import os

# Ensure project root is on sys.path for shared imports
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

import discord
from discord.ext import commands
from shared.config import DISCORD_TOKEN, GUILD_ID
from shared import database as db
from shared.logging_setup import setup_logging

log = setup_logging("core-bot")

GUILD = discord.Object(id=GUILD_ID)

intents = discord.Intents.default()
intents.message_content = True
intents.members = True

COGS = [
    "bots.core.cogs.errors",
    "bots.core.cogs.tickets",
    "bots.core.cogs.moderation",
    "bots.core.cogs.welcome",
    "bots.core.cogs.roles",
    "bots.core.cogs.audit",
    "bots.core.cogs.hotreload",
    "shared.help_cog",
]


class CoreBot(commands.Bot):
    def __init__(self):
        super().__init__(command_prefix="!", intents=intents)

    async def setup_hook(self):
        await db.init_db()
        log.info("Database initialized")

        for cog in COGS:
            try:
                await self.load_extension(cog)
                log.info("Loaded cog: %s", cog)
            except Exception:
                log.exception("Failed to load cog: %s", cog)

    async def on_ready(self):
        log.info("Core bot logged in as %s (ID: %d)", self.user, self.user.id)
        log.info("Guilds: %d", len(self.guilds))


bot = CoreBot()


@bot.tree.command(name="sync", description="Sync slash commands (owner only)")
@discord.app_commands.guilds(GUILD)
async def sync_commands(interaction: discord.Interaction):
    if interaction.user.id != interaction.guild.owner_id:
        return await interaction.response.send_message(
            "Only the server owner can sync commands.", ephemeral=True
        )

    await bot.tree.sync(guild=GUILD)
    await interaction.response.send_message(
        "Commands synced to this guild.", ephemeral=True
    )
    log.info("Commands synced by %s", interaction.user)


def main():
    bot.run(DISCORD_TOKEN, log_handler=None)


if __name__ == "__main__":
    main()
