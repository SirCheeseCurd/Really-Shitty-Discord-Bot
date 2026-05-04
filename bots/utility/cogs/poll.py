import logging
import asyncio

import discord
from discord import app_commands
from discord.ext import commands

from shared.config import GUILD_ID

log = logging.getLogger(__name__)

GUILD = discord.Object(id=GUILD_ID)

NUMBER_EMOJIS = ["1️⃣", "2️⃣", "3️⃣", "4️⃣", "5️⃣", "6️⃣", "7️⃣", "8️⃣", "9️⃣", "🔟"]
CHECKMARK = "✅"
POLL_TIMEOUT = 300  # seconds


class Poll(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot
        self.active_polls: dict[int, dict] = {}

    @app_commands.command(name="poll", description="Create a poll with up to 10 options")
    @app_commands.guilds(GUILD)
    @app_commands.describe(
        question="The poll question",
        option1="First option",
        option2="Second option",
        option3="Third option",
        option4="Fourth option",
        option5="Fifth option",
        option6="Sixth option",
        option7="Seventh option",
        option8="Eighth option",
        option9="Ninth option",
        option10="Tenth option",
    )
    async def poll(
        self,
        interaction: discord.Interaction,
        question: str,
        option1: str,
        option2: str,
        option3: str = None,
        option4: str = None,
        option5: str = None,
        option6: str = None,
        option7: str = None,
        option8: str = None,
        option9: str = None,
        option10: str = None,
    ):
        options = [o for o in [option1, option2, option3, option4, option5,
                               option6, option7, option8, option9, option10] if o]

        description = "\n".join(
            f"{NUMBER_EMOJIS[i]}  {opt}" for i, opt in enumerate(options)
        )
        embed = discord.Embed(
            title=f"📊  {question}",
            description=description,
            color=discord.Color.blurple(),
        )
        embed.set_footer(text=f"Poll by {interaction.user.display_name} • React {CHECKMARK} to end")

        await interaction.response.send_message(embed=embed)
        msg = await interaction.original_response()

        for i in range(len(options)):
            await msg.add_reaction(NUMBER_EMOJIS[i])
        await msg.add_reaction(CHECKMARK)

        self.active_polls[msg.id] = {
            "question": question,
            "options": options,
            "creator_id": interaction.user.id,
            "channel_id": interaction.channel_id,
        }
        log.info("Poll created by %s: %s", interaction.user, question)

        # Auto-close after timeout
        await asyncio.sleep(POLL_TIMEOUT)
        if msg.id in self.active_polls:
            await self._close_poll(msg)

    @commands.Cog.listener()
    async def on_raw_reaction_add(self, payload: discord.RawReactionActionEvent):
        if payload.message_id not in self.active_polls:
            return
        if str(payload.emoji) != CHECKMARK:
            return

        poll = self.active_polls[payload.message_id]
        if payload.user_id != poll["creator_id"]:
            return

        channel = self.bot.get_channel(poll["channel_id"])
        if channel is None:
            return
        msg = await channel.fetch_message(payload.message_id)
        await self._close_poll(msg)

    async def _close_poll(self, msg: discord.Message):
        poll = self.active_polls.pop(msg.id, None)
        if poll is None:
            return

        # Re-fetch to get updated reaction counts
        msg = await msg.channel.fetch_message(msg.id)

        results = []
        for i, opt in enumerate(poll["options"]):
            count = 0
            for reaction in msg.reactions:
                if str(reaction.emoji) == NUMBER_EMOJIS[i]:
                    count = reaction.count - 1  # subtract the bot's own reaction
                    break
            results.append((opt, count))

        total = sum(c for _, c in results)
        description_lines = []
        for opt, count in results:
            pct = (count / total * 100) if total > 0 else 0
            bar_len = round(pct / 5)
            bar = "█" * bar_len + "░" * (20 - bar_len)
            description_lines.append(f"**{opt}** — {count} vote(s) ({pct:.0f}%)\n{bar}")

        embed = discord.Embed(
            title=f"📊  Results: {poll['question']}",
            description="\n\n".join(description_lines),
            color=discord.Color.green(),
        )
        await msg.reply(embed=embed)
        log.info("Poll closed: %s", poll["question"])


async def setup(bot: commands.Bot):
    await bot.add_cog(Poll(bot))
