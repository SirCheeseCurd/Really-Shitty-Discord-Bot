import sys
import os

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

import discord
from discord.ext import commands
from shared.config import DISCORD_TOKEN, GUILD_ID
from shared import database as db
from shared.logging_setup import setup_logging

log = setup_logging("engagement-bot")

GUILD = discord.Object(id=GUILD_ID)

intents = discord.Intents.default()
intents.message_content = True
intents.members = True
intents.reactions = True

COGS = [
    "bots.engagement.cogs.xp",
    "bots.engagement.cogs.leaderboard",
    "bots.engagement.cogs.reaction_roles",
    "bots.engagement.cogs.starboard",
    "bots.engagement.cogs.analytics",
    "shared.help_cog",
]


class EngagementBot(commands.Bot):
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
        log.info("Engagement bot logged in as %s (ID: %d)", self.user, self.user.id)


bot = EngagementBot()


def main():
    bot.run(DISCORD_TOKEN, log_handler=None)


if __name__ == "__main__":
    main()
