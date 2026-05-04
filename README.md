# Discord Multi-Bot System

A modular Discord bot system with 4 specialized bots managed by a supervisor process.

## Architecture

```
supervisor/manager.py          -- spawns and monitors all bots
  |-- bots/core/main.py        -- tickets, moderation, welcome, roles, audit
  |-- bots/engagement/main.py  -- XP, leaderboard, reaction roles, starboard, analytics
  |-- bots/utility/main.py     -- polls, embeds, info, reminders, AFK, announcements
  |-- bots/admin/main.py       -- purge, slowmode, tempban, automod, backup, health
shared/                        -- config, database, logging (used by all bots)
```

## Quick Start

1. **Install dependencies**
   ```
   pip install -r requirements.txt
   ```

2. **Configure environment**
   ```
   cp .env.example .env
   ```
   Edit `.env` and fill in your values:
   - `DISCORD_TOKEN` -- your bot token from the Discord Developer Portal
   - `GUILD_ID` -- your server's ID (right-click server > Copy Server ID)
   - `MOD_ROLE` -- name of your moderator role (default: Golden_Programmer)
   - `ADMIN_ROLE` -- name of your admin role (default: Mayor)
   - `TICKET_CATEGORY` -- name of the category for ticket channels (default: Tickets)

3. **Run all bots**
   ```
   python -m supervisor.manager
   ```
   Or run a single bot:
   ```
   python -m bots.core.main
   ```

## Commands

### Core Bot
| Command | Description | Permission |
|---------|-------------|------------|
| /bonus | Open the ticket panel | MOD_ROLE or ADMIN_ROLE |
| /closeticket | Close current ticket | MOD_ROLE or ADMIN_ROLE |
| /warn | Warn a user | Moderate Members |
| /warnings | View user warnings | Moderate Members |
| /clearwarnings | Clear user warnings | Moderate Members |
| /kick | Kick a user | Kick Members |
| /ban | Ban a user | Ban Members |
| /mute | Timeout a user | Moderate Members |
| /unmute | Remove timeout | Moderate Members |
| /setwelcome | Set welcome channel | Manage Server |
| /addrole | Add role to user | Manage Roles |
| /removerole | Remove role from user | Manage Roles |
| /setauditlog | Set audit log channel | Manage Server |
| /sync | Sync slash commands | Server Owner |
| /reload | Hot-reload a cog | Bot Owner |
| /load | Load a cog | Bot Owner |
| /unload | Unload a cog | Bot Owner |
| /cogs | List loaded cogs | Bot Owner |
| /help | Browse all commands | Everyone |

### Engagement Bot
| Command | Description | Permission |
|---------|-------------|------------|
| /rank | Show your XP and level | Everyone |
| /setxp | Set a user's XP | Admin |
| /leaderboard | Top users by XP | Everyone |
| /reactionrole | Set up reaction roles | Manage Roles |
| /setstarboard | Set starboard channel | Manage Server |
| /setstarthreshold | Set star threshold | Manage Server |
| /analytics overview | 7-day activity summary | Manage Server |
| /analytics top_users | Most active users | Manage Server |
| /analytics top_channels | Most active channels | Manage Server |
| /analytics activity | Hourly heatmap | Manage Server |
| /analytics growth | Daily message trend | Manage Server |
| /help | Browse all commands | Everyone |

### Utility Bot
| Command | Description | Permission |
|---------|-------------|------------|
| /poll | Create a poll | Everyone |
| /embed | Build a custom embed | Everyone |
| /serverinfo | Server statistics | Everyone |
| /userinfo | User profile info | Everyone |
| /avatar | Show user avatar | Everyone |
| /remindme | Set a reminder | Everyone |
| /afk | Set AFK status | Everyone |
| /announce | Send announcement | Manage Server |
| /scheduleannounce | Schedule announcement | Manage Server |
| /help | Browse all commands | Everyone |

### Admin Bot
| Command | Description | Permission |
|---------|-------------|------------|
| /purge | Bulk delete messages | Manage Messages |
| /slowmode | Set channel slowmode | Manage Channels |
| /tempban | Temporary ban | Ban Members |
| /automod links | Toggle link filter | Manage Server |
| /automod spam | Toggle spam filter | Manage Server |
| /automod caps | Toggle caps filter | Manage Server |
| /backup | Export server config | Administrator |
| /botstats | Bot statistics | Everyone |
| /ping | Check latency | Everyone |
| /health | Supervisor dashboard | Manage Server |
| /help | Browse all commands | Everyone |

## Tools

### Ticket Manager GUI

A standalone Tkinter desktop app for managing tickets without Discord.

```
python -m tools.ticket_manager
```

Features:
- View all open/closed tickets in a sortable table
- Read full conversation logs for any ticket
- Close tickets directly from the GUI
- Auto-refreshes every 30 seconds
- No extra install needed (Tkinter is built into Python)

## Supervisor

The supervisor (`python -m supervisor.manager`) manages all bot processes:

- Auto-restarts crashed bots with exponential backoff (5s, 10s, 20s... up to 5min)
- Resets backoff after 60s of stable uptime
- Writes `supervisor_status.json` every 60s (read by `/health` command)
- Logs all lifecycle events
- Graceful shutdown on Ctrl+C

## Project Structure

```
shared/
  config.py           -- .env loading, all config variables
  database.py         -- SQLite with WAL mode, all table schemas and helpers
  logging_setup.py    -- per-bot file + console logging
  help_cog.py         -- /help command shared by all bots
  validation.py       -- input length limits, rate-limit helpers
bots/
  core/cogs/          -- tickets, moderation, welcome, roles, audit, errors, hotreload
  engagement/cogs/    -- xp, leaderboard, reaction_roles, starboard, analytics
  utility/cogs/       -- poll, embed_builder, info, remindme, afk, announcements
  admin/cogs/         -- purge, slowmode, tempban, automod, backup, botstats, health
supervisor/
  manager.py          -- process spawning, heartbeat, auto-restart
tools/
  ticket_manager.py   -- Tkinter GUI for local ticket management
```

## Requirements

- Python 3.10+
- discord.py 2.3+
- python-dotenv
- aiosqlite

## Security

- **Parameterized queries** -- all SQL uses `?` placeholders (no string interpolation)
- **Input validation** -- user-supplied text (reasons, AFK messages, reminders) is truncated to safe limits
- **Rate limiting** -- ticket creation has a 30s per-user cooldown to prevent spam
- **DB file permissions** -- `bot.db` is set to owner-only (chmod 600) on Linux/macOS
