import discord
from discord.ext import commands
from bot.config import DISCORD_TOKEN, GUILD_ID
from bot import database as db
import logging

# -- Logging setup -----------------------------------------------------------

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler("bot.log", encoding="utf-8"),
    ],
)
log = logging.getLogger("bot")

# -- Bot setup ---------------------------------------------------------------

GUILD = discord.Object(id=GUILD_ID)

intents = discord.Intents.default()
intents.message_content = True
intents.members = True  # Required for welcome/goodbye and moderation

COGS = [
    "bot.cogs.errors",
    "bot.cogs.tickets",
    "bot.cogs.moderation",
    "bot.cogs.welcome",
    "bot.cogs.roles",
    "bot.cogs.audit",
]


class PMIBot(commands.Bot):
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
        log.info("Logged in as %s (ID: %d)", self.user, self.user.id)
        log.info("Guilds: %d", len(self.guilds))


bot = PMIBot()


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
