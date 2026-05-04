import logging
import re
from datetime import datetime, timedelta, timezone

import discord
from discord import app_commands
from discord.ext import commands, tasks

from shared.config import GUILD_ID
from shared import database as db
from shared.validation import truncate, MAX_MESSAGE_LENGTH

log = logging.getLogger(__name__)

GUILD = discord.Object(id=GUILD_ID)

TIME_REGEX = re.compile(r"^(\d+)([mhd])$", re.IGNORECASE)
UNIT_MAP = {"m": "minutes", "h": "hours", "d": "days"}


def parse_time(raw: str) -> timedelta | None:
    match = TIME_REGEX.match(raw.strip())
    if not match:
        return None
    amount = int(match.group(1))
    unit = match.group(2).lower()
    return timedelta(**{UNIT_MAP[unit]: amount})


class RemindMe(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    async def cog_load(self):
        self.check_reminders.start()

    async def cog_unload(self):
        self.check_reminders.cancel()

    @app_commands.command(name="remindme", description="Set a reminder for later")
    @app_commands.guilds(GUILD)
    @app_commands.describe(
        time="When to remind you (e.g. 30m, 2h, 1d)",
        message="What to remind you about",
    )
    async def remindme(self, interaction: discord.Interaction, time: str, message: str):
        delta = parse_time(time)
        if delta is None:
            await interaction.response.send_message(
                "❌ Invalid time format. Use `30m`, `2h`, or `1d`.", ephemeral=True
            )
            return

        message = truncate(message, MAX_MESSAGE_LENGTH)
        remind_at = datetime.now(timezone.utc) + delta
        remind_at_str = remind_at.strftime("%Y-%m-%d %H:%M:%S")

        await db.add_reminder(
            user_id=interaction.user.id,
            channel_id=interaction.channel_id,
            message=message,
            remind_at=remind_at_str,
        )

        await interaction.response.send_message(
            f"⏰ I'll remind you {discord.utils.format_dt(remind_at, style='R')}: **{message}**",
            ephemeral=True,
        )
        log.info("Reminder set by %s for %s", interaction.user, remind_at_str)

    @tasks.loop(seconds=30)
    async def check_reminders(self):
        try:
            due = await db.get_due_reminders()
            for r in due:
                channel = self.bot.get_channel(r["channel_id"])
                if channel:
                    user = self.bot.get_user(r["user_id"])
                    mention = user.mention if user else f"<@{r['user_id']}>"
                    embed = discord.Embed(
                        title="⏰ Reminder",
                        description=r["message"],
                        color=discord.Color.orange(),
                    )
                    await channel.send(content=mention, embed=embed)
                await db.delete_reminder(r["id"])
        except Exception:
            log.exception("Error checking reminders")

    @check_reminders.before_loop
    async def before_check_reminders(self):
        await self.bot.wait_until_ready()


async def setup(bot: commands.Bot):
    await bot.add_cog(RemindMe(bot))
