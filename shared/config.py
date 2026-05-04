import os
from dotenv import load_dotenv

load_dotenv()

DISCORD_TOKEN: str = os.getenv("DISCORD_TOKEN", "")
GUILD_ID: int = int(os.getenv("GUILD_ID", "0"))
DB_PATH: str = os.getenv("DB_PATH", "bot.db")
LOG_LEVEL: str = os.getenv("LOG_LEVEL", "INFO")

# Ticket system
TICKET_CATEGORY: str = os.getenv("TICKET_CATEGORY", "Tickets")
MOD_ROLE: str = os.getenv("MOD_ROLE", "Golden_Programmer")
ADMIN_ROLE: str = os.getenv("ADMIN_ROLE", "Mayor")

if not DISCORD_TOKEN:
    raise ValueError("DISCORD_TOKEN not set in .env")
if GUILD_ID == 0:
    raise ValueError("GUILD_ID not set in .env")
