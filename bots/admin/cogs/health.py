import discord
from discord import app_commands
from discord.ext import commands
from shared.config import GUILD_ID
import json
import os
import logging

log = logging.getLogger(__name__)

GUILD = discord.Object(id=GUILD_ID)

STATUS_FILE = os.path.join(
    os.path.dirname(__file__), "..", "..", "..", "supervisor_status.json"
)


def _format_uptime(seconds: float) -> str:
    """Format seconds into human-readable uptime."""
    seconds = int(seconds)
    days, remainder = divmod(seconds, 86400)
    hours, remainder = divmod(remainder, 3600)
    minutes, secs = divmod(remainder, 60)
    parts = []
    if days:
        parts.append(f"{days}d")
    if hours:
        parts.append(f"{hours}h")
    if minutes:
        parts.append(f"{minutes}m")
    parts.append(f"{secs}s")
    return " ".join(parts)


class Health(commands.Cog):
    """Health dashboard -- reads supervisor status file."""

    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @app_commands.command(
        name="health",
        description="Show health status of all bots and the supervisor",
    )
    @app_commands.guilds(GUILD)
    @app_commands.checks.has_permissions(manage_guild=True)
    async def health(self, interaction: discord.Interaction):
        resolved = os.path.abspath(STATUS_FILE)

        if not os.path.exists(resolved):
            return await interaction.response.send_message(
                "Supervisor status file not found. Is the supervisor running?",
                ephemeral=True,
            )

        try:
            with open(resolved, "r") as f:
                data = json.load(f)
        except (json.JSONDecodeError, OSError) as e:
            return await interaction.response.send_message(
                f"Failed to read status file: {e}", ephemeral=True
            )

        embed = discord.Embed(
            title="System Health Dashboard",
            color=discord.Color.green(),
        )

        # Supervisor info
        sv_uptime = _format_uptime(data.get("supervisor_uptime", 0))
        embed.add_field(
            name="Supervisor",
            value=(
                f"PID: `{data.get('supervisor_pid', '?')}`\n"
                f"Uptime: {sv_uptime}\n"
                f"Updated: {data.get('updated_at', '?')}"
            ),
            inline=False,
        )

        # Per-bot status
        all_alive = True
        for bot_info in data.get("bots", []):
            alive = bot_info.get("alive", False)
            if not alive:
                all_alive = False

            status_icon = ">> ONLINE" if alive else "!! OFFLINE"
            uptime = _format_uptime(bot_info.get("uptime", 0))
            restarts = bot_info.get("restarts", 0)
            pid = bot_info.get("pid", "?")

            restart_warn = ""
            if restarts >= 5:
                restart_warn = " (!!)"
            elif restarts >= 2:
                restart_warn = " (!)"

            embed.add_field(
                name=f"{status_icon} {bot_info.get('name', 'unknown')}",
                value=(
                    f"PID: `{pid}`\n"
                    f"Uptime: {uptime}\n"
                    f"Restarts: {restarts}{restart_warn}"
                ),
                inline=True,
            )

        if not all_alive:
            embed.color = discord.Color.red()
            embed.set_footer(text="One or more bots are offline!")
        else:
            embed.set_footer(text="All systems operational")

        await interaction.response.send_message(embed=embed)


async def setup(bot: commands.Bot):
    await bot.add_cog(Health(bot))
