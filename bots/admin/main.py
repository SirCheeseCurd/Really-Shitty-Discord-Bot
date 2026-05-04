import sys
import os

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

import discord
from discord.ext import commands
from shared.config import DISCORD_TOKEN, GUILD_ID
from shared import database as db
from shared.logging_setup import setup_logging

log = setup_logging("admin-bot")

GUILD = discord.Object(id=GUILD_ID)

intents = discord.Intents.default()
intents.message_content = True
intents.members = True

COGS = [
    "bots.admin.cogs.purge",
    "bots.admin.cogs.slowmode",
    "bots.admin.cogs.tempban",
    "bots.admin.cogs.automod",
    "bots.admin.cogs.backup",
    "bots.admin.cogs.botstats",
    "bots.admin.cogs.health",
    "shared.help_cog",
]


class AdminBot(commands.Bot):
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
        log.info("Admin bot logged in as %s (ID: %d)", self.user, self.user.id)


bot = AdminBot()


def main():
    bot.run(DISCORD_TOKEN, log_handler=None)


if __name__ == "__main__":
    main()
