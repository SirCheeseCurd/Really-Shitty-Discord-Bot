import discord
from discord import app_commands
from discord.ext import commands
from shared import database as db
from shared.config import GUILD_ID, TICKET_CATEGORY, MOD_ROLE, ADMIN_ROLE
from shared.validation import Cooldown
import logging

log = logging.getLogger(__name__)

GUILD = discord.Object(id=GUILD_ID)
_ticket_cooldown = Cooldown(seconds=30)


class CloseTicketButton(discord.ui.View):
    """Persistent view attached to every ticket channel."""

    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(
        label="Close Ticket",
        style=discord.ButtonStyle.red,
        custom_id="ticket:close",
    )
    async def close_callback(
        self, interaction: discord.Interaction, button: discord.ui.Button
    ):
        await interaction.response.defer(ephemeral=True)

        closed = await db.close_ticket(interaction.channel.id)
        if not closed:
            await interaction.followup.send(
                "This channel is not an open ticket.", ephemeral=True
            )
            return

        await interaction.channel.send(
            embed=discord.Embed(
                title="Ticket Closed",
                description=f"Closed by {interaction.user.mention}",
                color=discord.Color.red(),
            )
        )

        await interaction.channel.set_permissions(
            interaction.guild.default_role,
            view_channel=False,
            send_messages=False,
        )
        await interaction.channel.edit(
            name=f"closed-{interaction.channel.name}"
        )

        log.info(
            "Ticket %s closed by %s (%d)",
            interaction.channel.name,
            interaction.user,
            interaction.user.id,
        )


class OpenTicketButton(discord.ui.View):
    """Persistent view for the /bonus embed -- opens a ticket."""

    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(
        label="Open Ticket",
        style=discord.ButtonStyle.green,
        custom_id="ticket:open",
    )
    async def open_callback(
        self, interaction: discord.Interaction, button: discord.ui.Button
    ):
        await interaction.response.defer(ephemeral=True)
        guild = interaction.guild
        user = interaction.user

        # Rate limit: 30s between ticket creations
        if remaining := _ticket_cooldown.check(user.id):
            await interaction.followup.send(
                f"Please wait {remaining:.0f}s before opening another ticket.",
                ephemeral=True,
            )
            return

        existing = await db.get_open_ticket_for_user(user.id)
        if existing:
            await interaction.followup.send(
                f"You already have an open ticket: <#{existing['channel_id']}>",
                ephemeral=True,
            )
            return

        category = discord.utils.get(guild.categories, name=TICKET_CATEGORY)
        if not category:
            await interaction.followup.send(
                f"No '{TICKET_CATEGORY}' category found. Ask an admin to create one.",
                ephemeral=True,
            )
            return

        ticket_number = await db.get_next_ticket_number()
        channel_name = f"ticket-{ticket_number}"

        mod_role = discord.utils.get(guild.roles, name=MOD_ROLE)
        overwrites = {
            guild.default_role: discord.PermissionOverwrite(view_channel=False),
            user: discord.PermissionOverwrite(
                view_channel=True, send_messages=True, attach_files=True
            ),
        }
        if mod_role:
            overwrites[mod_role] = discord.PermissionOverwrite(
                view_channel=True, send_messages=True
            )

        channel = await guild.create_text_channel(
            name=channel_name, category=category, overwrites=overwrites
        )

        await db.create_ticket(ticket_number, user.id, channel.id)
        _ticket_cooldown.trigger(user.id)

        embed = discord.Embed(
            title=f"Ticket #{ticket_number}",
            description=(
                f"{user.mention} -- please provide your **username**, **amount**, "
                "and **proof**.\n\nA staff member will review your ticket shortly."
            ),
            color=discord.Color.green(),
        )
        await channel.send(embed=embed, view=CloseTicketButton())

        await interaction.followup.send(
            f"Ticket created: {channel.mention}", ephemeral=True
        )

        log.info(
            "Ticket #%s created by %s (%d) in #%s",
            ticket_number,
            user,
            user.id,
            channel_name,
        )


class Tickets(commands.Cog):
    """Ticket system cog."""

    def __init__(self, bot: commands.Bot):
        self.bot = bot

    async def cog_load(self):
        self.bot.add_view(OpenTicketButton())
        self.bot.add_view(CloseTicketButton())

    @app_commands.command(
        name="bonus",
        description="Opens the bonus ticket panel",
    )
    @app_commands.guilds(GUILD)
    @app_commands.checks.has_any_role(MOD_ROLE, ADMIN_ROLE)
    async def bonus(self, interaction: discord.Interaction):
        embed = discord.Embed(
            title="Bonus Application",
            description="Click the button below to open a ticket and apply for a bonus.",
            color=discord.Color.blurple(),
        )
        await interaction.response.send_message(embed=embed, view=OpenTicketButton())

    @app_commands.command(
        name="closeticket",
        description="Close the current ticket channel",
    )
    @app_commands.guilds(GUILD)
    @app_commands.checks.has_any_role(MOD_ROLE, ADMIN_ROLE)
    async def closeticket(self, interaction: discord.Interaction):
        closed = await db.close_ticket(interaction.channel.id)
        if not closed:
            await interaction.response.send_message(
                "This channel is not an open ticket.", ephemeral=True
            )
            return

        await interaction.response.send_message(
            embed=discord.Embed(
                title="Ticket Closed",
                description=f"Closed by {interaction.user.mention}",
                color=discord.Color.red(),
            )
        )
        await interaction.channel.edit(
            name=f"closed-{interaction.channel.name}"
        )


async def setup(bot: commands.Bot):
    await bot.add_cog(Tickets(bot))
