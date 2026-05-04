import discord
from discord import app_commands
from discord.ext import commands
from shared.config import GUILD_ID
import logging

log = logging.getLogger(__name__)

GUILD = discord.Object(id=GUILD_ID)


class Help(commands.Cog):
    """Auto-generated help command that lists all registered slash commands."""

    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @app_commands.command(name="help", description="List all available commands")
    @app_commands.guilds(GUILD)
    @app_commands.describe(command="Get details for a specific command")
    async def help_cmd(
        self, interaction: discord.Interaction, command: str | None = None
    ):
        tree = self.bot.tree
        cmds = tree.get_commands(guild=GUILD)

        if command:
            # Find specific command (supports "group subcommand" syntax)
            parts = command.strip().split()
            target = None
            for cmd in cmds:
                if cmd.name == parts[0]:
                    target = cmd
                    break

            if target is None:
                return await interaction.response.send_message(
                    f"Command `/{parts[0]}` not found.", ephemeral=True
                )

            # If it's a group and user specified a subcommand
            if isinstance(target, app_commands.Group) and len(parts) > 1:
                sub = None
                for c in target.commands:
                    if c.name == parts[1]:
                        sub = c
                        break
                if sub:
                    target = sub

            embed = discord.Embed(
                title=f"/{target.qualified_name}",
                description=target.description or "No description",
                color=discord.Color.blurple(),
            )

            # Show parameters if it's a regular command
            if isinstance(target, app_commands.Command) and target.parameters:
                params = []
                for p in target.parameters:
                    req = "(required)" if p.required else "(optional)"
                    params.append(f"`{p.name}` -- {p.description or 'No description'} {req}")
                embed.add_field(
                    name="Parameters", value="\n".join(params), inline=False
                )

            # Show subcommands if it's a group
            if isinstance(target, app_commands.Group):
                subs = [f"`/{target.name} {c.name}` -- {c.description}" for c in target.commands]
                embed.add_field(
                    name="Subcommands", value="\n".join(subs), inline=False
                )

            return await interaction.response.send_message(embed=embed, ephemeral=True)

        # List all commands grouped by type
        groups = {}
        standalone = []

        for cmd in sorted(cmds, key=lambda c: c.name):
            if isinstance(cmd, app_commands.Group):
                subs = [f"`/{cmd.name} {c.name}` -- {c.description}" for c in cmd.commands]
                groups[cmd.name] = subs
            else:
                standalone.append(f"`/{cmd.name}` -- {cmd.description}")

        embed = discord.Embed(
            title="Available Commands",
            color=discord.Color.blurple(),
        )

        if standalone:
            # Split into chunks of 15 to avoid embed field limits
            for i in range(0, len(standalone), 15):
                chunk = standalone[i:i + 15]
                name = "Commands" if i == 0 else "Commands (cont.)"
                embed.add_field(name=name, value="\n".join(chunk), inline=False)

        for group_name, subs in sorted(groups.items()):
            embed.add_field(
                name=f"/{group_name}", value="\n".join(subs), inline=False
            )

        embed.set_footer(text="Use /help <command> for details on a specific command")
        await interaction.response.send_message(embed=embed, ephemeral=True)


async def setup(bot: commands.Bot):
    await bot.add_cog(Help(bot))
