import discord
import datetime
from discord.ext import commands
import logging
import os
import json
from discord import app_commands
#Intents
intents = discord.Intents.default()
intents.message_content = True  

#Ticket File
TICKET_FILE = 'tickets.json'


#Load Ticket Data
#def load_data():
  #if not os.path.exists(TICKET_FILE):
    #with open(TICKET_FILE, "w") as f:
     #  json.dump({"total_tickets": 0}, f)
  #with open(TICKET_FILE, "r") as f:
     # return json.load(f)

#SAVE Ticket Dadta 
#def save_data(data):
  # with open(TICKET_FILE, "w") as f:
    #  json.dump(data, f, indent=4)

#tickets = load_data()
#tickets["total_tickets"] += 1
#save_data(tickets)

bot = commands.Bot(command_prefix='!', intents=intents)
#Building the Bonus button
class View(discord.ui.View):
  @discord.ui.button(label="Bonus", style=discord.ButtonStyle.gray)
  async def button_callback(self, interaction: discord.Interaction, button: discord.ui.Button):
   
   guild = interaction.guild
   category = discord.utils.get(guild.categories, name="Tickets")
   user = interaction.user
   
  
   tickets_category = category
   
   ticket_count = len(tickets_category.channels) + 1
   ticket_number = str(ticket_count).zfill(4)
   channel_name = f"ticket-{ticket_number}"
   
   mode_role = discord.utils.get(guild.roles, name="Golden_Programmer")
   
   overwrites = {
     guild.default_role: discord.PermissionOverwrite(view_channel=False),
      user: discord.PermissionOverwrite(view_channel=True, send_messages=True),
      mode_role: discord.PermissionOverwrite(view_channel=True, send_messages=True)
   }
   await interaction.response.defer(ephemeral=True)
   channel = await guild.create_text_channel(name=channel_name, category=category, overwrites=overwrites)
   await channel.send(f"{user.mention} Please put your username , amount, and proof" )


#Tells when bot is on 
@bot.event
async def on_ready():
  print(f'Logged on as {bot.user}! {datetime.datetime.now()}')
   

@bot.event
async def setup_hook():
   await bot.tree.sync(guild=GuildId)
   print("Synced")

#Sever ID 
GuildId = discord.Object(id=Your Guild Id)



#@discord.ui.button(label="Help", style=discord.ButtonStyle.grey)
#  async def one_button_callback(self, button, interaction: discord.interaction, button: discord.ui.Button):
#    await button.response.send_message("working Help")


#Commands
#@bot.tree.command(name="audit", description="Audits Bonuses", guild=GuildId)
#async def sayAudit(Interaction: discord.Interaction):
#   await Interaction.response.send_message("Audit Working")

#Sends The Bonus Embeb
@app_commands.checks.has_any_role("Golden_Programmer", "Mayor")
@bot.tree.command(name="bonus", description="Opens Bonus Ticket", guild=GuildId)
async def sayBonus(interaction: discord.Interaction):
   embed = discord.Embed(title="Bonues", description="Apply for a Bonus By Opening a ticket")
   await interaction.response.send_message(embed=embed, view=View())
 



#Run the token 
bot.run('Your Token Here') 
