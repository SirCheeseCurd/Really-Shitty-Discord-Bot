import logging
import re
from datetime import datetime, timedelta, timezone

import discord
from discord import app_commands
from discord.ext import commands, tasks

from shared.config import GUILD_ID
from shared import database as db
from shared.validation import truncate, MAX_REASON_LENGTH

log = logging.getLogger(__name__)
GUILD = discord.Object(id=GUILD_ID)

DURATION_RE = re.compile(r"^(\d+)([hdm])$", re.IGNORECASE)
UNITS = {"h": "hours", "d": "days", "m": "minutes"}


def parse_duration(text: str) -> timedelta | None:
    match = DURATION_RE.match(text.strip())
    if not match:
        return None
    value, unit = int(match.group(1)), match.group(2).lower()
    return timedelta(**{UNITS[unit]: value})


class TempBan(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    async def cog_load(self):
        conn = await db.get_db()
        try:
            await conn.execute(
                """
                CREATE TABLE IF NOT EXISTS temp_bans (
                    user_id INTEGER PRIMARY KEY,
                    guild_id INTEGER NOT NULL,
                    expires_at TEXT NOT NULL,
                    reason TEXT
                )
                """
            )
            await conn.commit()
        finally:
            await conn.close()
        self.check_expired_bans.start()

    async def cog_unload(self):
        self.check_expired_bans.cancel()

    @tasks.loop(seconds=60)
    async def check_expired_bans(self):
        now = datetime.now(timezone.utc).isoformat()
        conn = await db.get_db()
        try:
            cursor = await conn.execute(
                "SELECT user_id, guild_id FROM temp_bans WHERE expires_at <= ?",
                (now,),
            )
            rows = await cursor.fetchall()
            for row in rows:
                guild = self.bot.get_guild(row["guild_id"])
                if guild is None:
                    continue
                try:
                    await guild.unban(discord.Object(id=row["user_id"]), reason="Temp ban expired")
                    log.info("Unbanned user %d (temp ban expired)", row["user_id"])
                except discord.NotFound:
                    log.debug("User %d already unbanned", row["user_id"])
                await conn.execute("DELETE FROM temp_bans WHERE user_id = ?", (row["user_id"],))
            await conn.commit()
        finally:
            await conn.close()

    @check_expired_bans.before_loop
    async def before_check(self):
        await self.bot.wait_until_ready()

    @app_commands.command(name="tempban", description="Temporarily ban a user")
    @app_commands.describe(
        user="The member to ban",
        duration='Duration (e.g. "1h", "1d", "7d")',
        reason="Reason for the ban",
    )
    @app_commands.guilds(GUILD)
    @app_commands.checks.has_permissions(ban_members=True)
    async def tempban(
        self,
        interaction: discord.Interaction,
        user: discord.Member,
        duration: str,
        reason: str | None = None,
    ):
        delta = parse_duration(duration)
        if delta is None:
            await interaction.response.send_message(
                '❌ Invalid duration format. Use e.g. "30m", "1h", "7d".',
                ephemeral=True,
            )
            return

        expires_at = datetime.now(timezone.utc) + delta
        ban_reason = truncate(reason or "No reason provided", MAX_REASON_LENGTH)

        await interaction.guild.ban(user, reason=f"Temp ban: {ban_reason} (expires {expires_at})")

        conn = await db.get_db()
        try:
            await conn.execute(
                "INSERT OR REPLACE INTO temp_bans (user_id, guild_id, expires_at, reason) "
                "VALUES (?, ?, ?, ?)",
                (user.id, interaction.guild.id, expires_at.isoformat(), ban_reason),
            )
            await conn.commit()
        finally:
            await conn.close()

        await interaction.response.send_message(
            f"🔨 **{user}** has been temporarily banned for **{duration}**.\nReason: {ban_reason}",
            ephemeral=True,
        )
        log.info("%s temp-banned %s for %s: %s", interaction.user, user, duration, ban_reason)


async def setup(bot: commands.Bot):
    await bot.add_cog(TempBan(bot))
