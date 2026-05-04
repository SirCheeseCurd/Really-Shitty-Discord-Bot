import discord
from discord import app_commands
from discord.ext import commands
from shared import database as db
from shared.config import GUILD_ID
import logging

log = logging.getLogger(__name__)

GUILD = discord.Object(id=GUILD_ID)


class Analytics(commands.Cog):
    """Message activity tracking and analytics dashboard."""

    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @commands.Cog.listener()
    async def on_message(self, message: discord.Message):
        if message.author.bot or not message.guild:
            return
        conn = await db.get_db()
        try:
            await conn.execute(
                "INSERT INTO message_activity (user_id, channel_id, guild_id) VALUES (?, ?, ?)",
                (message.author.id, message.channel.id, message.guild.id),
            )
            await conn.commit()
        finally:
            await conn.close()

    # -- /analytics group ----------------------------------------------------

    analytics_group = app_commands.Group(
        name="analytics",
        description="Server activity analytics",
        guild_ids=[GUILD_ID],
    )

    @analytics_group.command(name="overview", description="Activity overview for the last 7 days")
    @app_commands.checks.has_permissions(manage_guild=True)
    async def overview(self, interaction: discord.Interaction):
        conn = await db.get_db()
        try:
            # Total messages last 7 days
            cur = await conn.execute(
                "SELECT COUNT(*) FROM message_activity "
                "WHERE guild_id = ? AND timestamp >= datetime('now', '-7 days')",
                (interaction.guild.id,),
            )
            total_7d = (await cur.fetchone())[0]

            # Total messages last 24 hours
            cur = await conn.execute(
                "SELECT COUNT(*) FROM message_activity "
                "WHERE guild_id = ? AND timestamp >= datetime('now', '-1 day')",
                (interaction.guild.id,),
            )
            total_24h = (await cur.fetchone())[0]

            # Unique active users last 7 days
            cur = await conn.execute(
                "SELECT COUNT(DISTINCT user_id) FROM message_activity "
                "WHERE guild_id = ? AND timestamp >= datetime('now', '-7 days')",
                (interaction.guild.id,),
            )
            unique_users = (await cur.fetchone())[0]

            # Busiest hour (last 7 days)
            cur = await conn.execute(
                "SELECT strftime('%H', timestamp) as hour, COUNT(*) as cnt "
                "FROM message_activity "
                "WHERE guild_id = ? AND timestamp >= datetime('now', '-7 days') "
                "GROUP BY hour ORDER BY cnt DESC LIMIT 1",
                (interaction.guild.id,),
            )
            busiest = await cur.fetchone()
            busiest_hour = f"{busiest[0]}:00 UTC ({busiest[1]} msgs)" if busiest else "N/A"

        finally:
            await conn.close()

        embed = discord.Embed(
            title="Server Analytics -- Overview",
            color=discord.Color.teal(),
        )
        embed.add_field(name="Messages (24h)", value=f"{total_24h:,}", inline=True)
        embed.add_field(name="Messages (7d)", value=f"{total_7d:,}", inline=True)
        embed.add_field(name="Active Users (7d)", value=f"{unique_users:,}", inline=True)
        embed.add_field(name="Busiest Hour (7d)", value=busiest_hour, inline=True)
        embed.add_field(
            name="Avg/Day (7d)",
            value=f"{total_7d / 7:,.0f}",
            inline=True,
        )
        await interaction.response.send_message(embed=embed)

    @analytics_group.command(name="top_users", description="Most active users")
    @app_commands.describe(days="Lookback period in days (default 7)", limit="Number of users (default 10)")
    @app_commands.checks.has_permissions(manage_guild=True)
    async def top_users(
        self, interaction: discord.Interaction, days: int = 7, limit: int = 10
    ):
        limit = max(1, min(limit, 25))
        days = max(1, min(days, 90))
        conn = await db.get_db()
        try:
            cur = await conn.execute(
                "SELECT user_id, COUNT(*) as cnt FROM message_activity "
                "WHERE guild_id = ? AND timestamp >= datetime('now', ? || ' days') "
                "GROUP BY user_id ORDER BY cnt DESC LIMIT ?",
                (interaction.guild.id, f"-{days}", limit),
            )
            rows = await cur.fetchall()
        finally:
            await conn.close()

        if not rows:
            return await interaction.response.send_message(
                "No activity data yet.", ephemeral=True
            )

        medals = ["[1st]", "[2nd]", "[3rd]"]
        lines = []
        for i, row in enumerate(rows):
            prefix = medals[i] if i < 3 else f"#{i+1}"
            lines.append(f"{prefix} <@{row[0]}> -- **{row[1]:,}** messages")

        embed = discord.Embed(
            title=f"Most Active Users -- Last {days} Days",
            description="\n".join(lines),
            color=discord.Color.gold(),
        )
        await interaction.response.send_message(embed=embed)

    @analytics_group.command(name="top_channels", description="Most active channels")
    @app_commands.describe(days="Lookback period in days (default 7)", limit="Number of channels (default 10)")
    @app_commands.checks.has_permissions(manage_guild=True)
    async def top_channels(
        self, interaction: discord.Interaction, days: int = 7, limit: int = 10
    ):
        limit = max(1, min(limit, 25))
        days = max(1, min(days, 90))
        conn = await db.get_db()
        try:
            cur = await conn.execute(
                "SELECT channel_id, COUNT(*) as cnt FROM message_activity "
                "WHERE guild_id = ? AND timestamp >= datetime('now', ? || ' days') "
                "GROUP BY channel_id ORDER BY cnt DESC LIMIT ?",
                (interaction.guild.id, f"-{days}", limit),
            )
            rows = await cur.fetchall()
        finally:
            await conn.close()

        if not rows:
            return await interaction.response.send_message(
                "No activity data yet.", ephemeral=True
            )

        medals = ["[1st]", "[2nd]", "[3rd]"]
        lines = []
        for i, row in enumerate(rows):
            prefix = medals[i] if i < 3 else f"#{i+1}"
            lines.append(f"{prefix} <#{row[0]}> -- **{row[1]:,}** messages")

        embed = discord.Embed(
            title=f"Most Active Channels -- Last {days} Days",
            description="\n".join(lines),
            color=discord.Color.blue(),
        )
        await interaction.response.send_message(embed=embed)

    @analytics_group.command(name="activity", description="Hourly activity heatmap for the last 7 days")
    @app_commands.checks.has_permissions(manage_guild=True)
    async def activity(self, interaction: discord.Interaction):
        conn = await db.get_db()
        try:
            cur = await conn.execute(
                "SELECT strftime('%H', timestamp) as hour, COUNT(*) as cnt "
                "FROM message_activity "
                "WHERE guild_id = ? AND timestamp >= datetime('now', '-7 days') "
                "GROUP BY hour ORDER BY hour",
                (interaction.guild.id,),
            )
            rows = await cur.fetchall()
        finally:
            await conn.close()

        if not rows:
            return await interaction.response.send_message(
                "No activity data yet.", ephemeral=True
            )

        # Build hourly map (00-23)
        hourly = {f"{h:02d}": 0 for h in range(24)}
        max_count = 1
        for row in rows:
            hourly[row[0]] = row[1]
            if row[1] > max_count:
                max_count = row[1]

        # ASCII bar chart
        lines = []
        for hour in sorted(hourly.keys()):
            count = hourly[hour]
            bar_len = int((count / max_count) * 15) if max_count > 0 else 0
            bar = "#" * bar_len
            lines.append(f"`{hour}:00` {bar} {count}")

        embed = discord.Embed(
            title="Hourly Activity -- Last 7 Days (UTC)",
            description="\n".join(lines),
            color=discord.Color.purple(),
        )
        await interaction.response.send_message(embed=embed)

    @analytics_group.command(name="growth", description="Daily message trend")
    @app_commands.describe(days="Number of days to show (default 14)")
    @app_commands.checks.has_permissions(manage_guild=True)
    async def growth(self, interaction: discord.Interaction, days: int = 14):
        days = max(1, min(days, 60))
        conn = await db.get_db()
        try:
            cur = await conn.execute(
                "SELECT date(timestamp) as day, COUNT(*) as cnt "
                "FROM message_activity "
                "WHERE guild_id = ? AND timestamp >= datetime('now', ? || ' days') "
                "GROUP BY day ORDER BY day",
                (interaction.guild.id, f"-{days}"),
            )
            rows = await cur.fetchall()
        finally:
            await conn.close()

        if not rows:
            return await interaction.response.send_message(
                "No activity data yet.", ephemeral=True
            )

        max_count = max(r[1] for r in rows) or 1
        lines = []
        for row in rows:
            bar_len = int((row[1] / max_count) * 12)
            bar = "#" * bar_len
            lines.append(f"`{row[0]}` {bar} {row[1]:,}")

        embed = discord.Embed(
            title=f"Daily Messages -- Last {days} Days",
            description="\n".join(lines),
            color=discord.Color.dark_teal(),
        )
        await interaction.response.send_message(embed=embed)


async def setup(bot: commands.Bot):
    await bot.add_cog(Analytics(bot))
