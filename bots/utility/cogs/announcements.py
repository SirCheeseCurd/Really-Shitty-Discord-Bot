import logging
import re
from datetime import datetime, timedelta, timezone

import discord
from discord import app_commands
from discord.ext import commands, tasks

from shared.config import GUILD_ID
from shared import database as db

log = logging.getLogger(__name__)

GUILD = discord.Object(id=GUILD_ID)

TIME_REGEX = re.compile(r"^(\d+)([mhd])$", re.IGNORECASE)
UNIT_MAP = {"m": "minutes", "h": "hours", "d": "days"}

ANNOUNCEMENT_PREFIX = "[SCHEDULED_ANNOUNCE]"


def parse_time(raw: str) -> timedelta | None:
    match = TIME_REGEX.match(raw.strip())
    if not match:
        return None
    amount = int(match.group(1))
    unit = match.group(2).lower()
    return timedelta(**{UNIT_MAP[unit]: amount})


class Announcements(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    async def cog_load(self):
        self.check_scheduled.start()

    async def cog_unload(self):
        self.check_scheduled.cancel()

    @app_commands.command(name="announce", description="Send an announcement embed to a channel")
    @app_commands.guilds(GUILD)
    @app_commands.checks.has_permissions(manage_guild=True)
    @app_commands.describe(
        channel="Channel to send the announcement in",
        message="Announcement message",
    )
    async def announce(
        self,
        interaction: discord.Interaction,
        channel: discord.TextChannel,
        message: str,
    ):
        embed = discord.Embed(
            title="📢 Announcement",
            description=message,
            color=discord.Color.gold(),
            timestamp=datetime.now(timezone.utc),
        )
        embed.set_footer(
            text=f"Announced by {interaction.user.display_name}",
            icon_url=interaction.user.display_avatar.url,
        )

        await channel.send(embed=embed)
        await interaction.response.send_message(
            f"✅ Announcement sent to {channel.mention}!", ephemeral=True
        )
        log.info("Announcement by %s in #%s", interaction.user, channel.name)

    @app_commands.command(
        name="scheduleannounce",
        description="Schedule an announcement for later",
    )
    @app_commands.guilds(GUILD)
    @app_commands.checks.has_permissions(manage_guild=True)
    @app_commands.describe(
        channel="Channel to send the announcement in",
        time="When to send (e.g. 30m, 2h, 1d)",
        message="Announcement message",
    )
    async def scheduleannounce(
        self,
        interaction: discord.Interaction,
        channel: discord.TextChannel,
        time: str,
        message: str,
    ):
        delta = parse_time(time)
        if delta is None:
            await interaction.response.send_message(
                "❌ Invalid time format. Use `30m`, `2h`, or `1d`.", ephemeral=True
            )
            return

        send_at = datetime.now(timezone.utc) + delta
        send_at_str = send_at.strftime("%Y-%m-%d %H:%M:%S")

        # Store as a reminder with a special prefix so the task can identify it
        stored_message = f"{ANNOUNCEMENT_PREFIX}{channel.id}|{message}"
        await db.add_reminder(
            user_id=interaction.user.id,
            channel_id=interaction.channel_id,
            message=stored_message,
            remind_at=send_at_str,
        )

        await interaction.response.send_message(
            f"✅ Announcement scheduled for {discord.utils.format_dt(send_at, style='R')} "
            f"in {channel.mention}.",
            ephemeral=True,
        )
        log.info(
            "Scheduled announcement by %s for %s in #%s",
            interaction.user,
            send_at_str,
            channel.name,
        )

    @tasks.loop(seconds=30)
    async def check_scheduled(self):
        try:
            due = await db.get_due_reminders()
            for r in due:
                if not r["message"].startswith(ANNOUNCEMENT_PREFIX):
                    continue
                payload = r["message"][len(ANNOUNCEMENT_PREFIX):]
                channel_id_str, announcement = payload.split("|", 1)
                channel = self.bot.get_channel(int(channel_id_str))
                if channel:
                    embed = discord.Embed(
                        title="📢 Scheduled Announcement",
                        description=announcement,
                        color=discord.Color.gold(),
                        timestamp=datetime.now(timezone.utc),
                    )
                    await channel.send(embed=embed)
                await db.delete_reminder(r["id"])
        except Exception:
            log.exception("Error checking scheduled announcements")

    @check_scheduled.before_loop
    async def before_check_scheduled(self):
        await self.bot.wait_until_ready()


async def setup(bot: commands.Bot):
    await bot.add_cog(Announcements(bot))
