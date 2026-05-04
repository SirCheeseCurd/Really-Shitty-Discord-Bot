import io
import json
import logging
from datetime import datetime, timezone

import discord
from discord import app_commands
from discord.ext import commands

from shared.config import GUILD_ID

log = logging.getLogger(__name__)
GUILD = discord.Object(id=GUILD_ID)


class Backup(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @app_commands.command(name="backup", description="Export server configuration to JSON")
    @app_commands.guilds(GUILD)
    @app_commands.checks.has_permissions(administrator=True)
    async def backup(self, interaction: discord.Interaction):
        await interaction.response.defer(ephemeral=True)

        guild = interaction.guild
        data = {
            "name": guild.name,
            "id": guild.id,
            "owner_id": guild.owner_id,
            "created_at": guild.created_at.isoformat(),
            "backup_at": datetime.now(timezone.utc).isoformat(),
            "verification_level": str(guild.verification_level),
            "default_notifications": str(guild.default_notifications),
            "explicit_content_filter": str(guild.explicit_content_filter),
            "roles": [
                {
                    "name": r.name,
                    "id": r.id,
                    "color": str(r.color),
                    "permissions": r.permissions.value,
                    "position": r.position,
                    "hoist": r.hoist,
                    "mentionable": r.mentionable,
                }
                for r in guild.roles
            ],
            "channels": [
                {
                    "name": c.name,
                    "id": c.id,
                    "type": str(c.type),
                    "position": c.position,
                    "category": c.category.name if c.category else None,
                }
                for c in guild.channels
            ],
        }

        buf = io.BytesIO(json.dumps(data, indent=2).encode())
        filename = f"backup-{guild.id}-{datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S')}.json"

        await interaction.followup.send(
            "📦 Server backup complete!",
            file=discord.File(buf, filename=filename),
            ephemeral=True,
        )
        log.info("%s created a server backup", interaction.user)


async def setup(bot: commands.Bot):
    await bot.add_cog(Backup(bot))
