import aiosqlite
import os
import stat
import sys
from pathlib import Path
from shared.config import DB_PATH

_SCHEMA = """
CREATE TABLE IF NOT EXISTS tickets (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ticket_number TEXT UNIQUE NOT NULL,
    user_id INTEGER NOT NULL,
    channel_id INTEGER NOT NULL,
    status TEXT NOT NULL DEFAULT 'open',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    closed_at TIMESTAMP
);

CREATE TABLE IF NOT EXISTS warnings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    moderator_id INTEGER NOT NULL,
    reason TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS config (
    key TEXT PRIMARY KEY,
    value TEXT
);

CREATE TABLE IF NOT EXISTS xp (
    user_id INTEGER PRIMARY KEY,
    xp INTEGER NOT NULL DEFAULT 0,
    level INTEGER NOT NULL DEFAULT 0,
    last_message TIMESTAMP
);

CREATE TABLE IF NOT EXISTS reaction_roles (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    message_id INTEGER NOT NULL,
    emoji TEXT NOT NULL,
    role_id INTEGER NOT NULL,
    UNIQUE(message_id, emoji)
);

CREATE TABLE IF NOT EXISTS reminders (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    channel_id INTEGER NOT NULL,
    message TEXT NOT NULL,
    remind_at TIMESTAMP NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS starboard (
    message_id INTEGER PRIMARY KEY,
    starboard_message_id INTEGER,
    star_count INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS afk (
    user_id INTEGER PRIMARY KEY,
    message TEXT NOT NULL DEFAULT 'AFK',
    set_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS message_activity (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    channel_id INTEGER NOT NULL,
    guild_id INTEGER NOT NULL,
    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_activity_ts ON message_activity(timestamp);
CREATE INDEX IF NOT EXISTS idx_activity_user ON message_activity(user_id);
CREATE INDEX IF NOT EXISTS idx_activity_channel ON message_activity(channel_id);
"""


async def get_db() -> aiosqlite.Connection:
    """Return a connection with WAL mode and busy timeout."""
    db = await aiosqlite.connect(DB_PATH)
    db.row_factory = aiosqlite.Row
    await db.execute("PRAGMA journal_mode=WAL")
    await db.execute("PRAGMA busy_timeout=5000")
    return db


async def init_db() -> None:
    """Create tables if they don't exist and restrict file permissions."""
    db = await get_db()
    try:
        await db.executescript(_SCHEMA)
        await db.commit()
    finally:
        await db.close()

    # Restrict DB file to owner-only access (Linux/macOS)
    if sys.platform != "win32":
        db_path = Path(DB_PATH)
        for suffix in ("", "-wal", "-shm"):
            p = db_path.parent / (db_path.name + suffix)
            if p.exists():
                p.chmod(stat.S_IRUSR | stat.S_IWUSR)  # 600


# -- Ticket helpers ----------------------------------------------------------

async def get_next_ticket_number() -> str:
    db = await get_db()
    try:
        cursor = await db.execute(
            "SELECT MAX(CAST(ticket_number AS INTEGER)) FROM tickets"
        )
        row = await cursor.fetchone()
        next_num = (row[0] or 0) + 1
        return str(next_num).zfill(4)
    finally:
        await db.close()


async def create_ticket(ticket_number: str, user_id: int, channel_id: int) -> int:
    db = await get_db()
    try:
        cursor = await db.execute(
            "INSERT INTO tickets (ticket_number, user_id, channel_id) VALUES (?, ?, ?)",
            (ticket_number, user_id, channel_id),
        )
        await db.commit()
        return cursor.lastrowid
    finally:
        await db.close()


async def close_ticket(channel_id: int) -> bool:
    db = await get_db()
    try:
        cursor = await db.execute(
            "UPDATE tickets SET status = 'closed', closed_at = CURRENT_TIMESTAMP "
            "WHERE channel_id = ? AND status = 'open'",
            (channel_id,),
        )
        await db.commit()
        return cursor.rowcount > 0
    finally:
        await db.close()


async def get_open_ticket_for_user(user_id: int) -> dict | None:
    db = await get_db()
    try:
        cursor = await db.execute(
            "SELECT * FROM tickets WHERE user_id = ? AND status = 'open'",
            (user_id,),
        )
        row = await cursor.fetchone()
        return dict(row) if row else None
    finally:
        await db.close()


# -- Warning helpers ---------------------------------------------------------

async def add_warning(user_id: int, moderator_id: int, reason: str) -> int:
    db = await get_db()
    try:
        cursor = await db.execute(
            "INSERT INTO warnings (user_id, moderator_id, reason) VALUES (?, ?, ?)",
            (user_id, moderator_id, reason),
        )
        await db.commit()
        return cursor.lastrowid
    finally:
        await db.close()


async def get_warnings(user_id: int) -> list[dict]:
    db = await get_db()
    try:
        cursor = await db.execute(
            "SELECT * FROM warnings WHERE user_id = ? ORDER BY created_at DESC",
            (user_id,),
        )
        rows = await cursor.fetchall()
        return [dict(r) for r in rows]
    finally:
        await db.close()


async def clear_warnings(user_id: int) -> int:
    db = await get_db()
    try:
        cursor = await db.execute(
            "DELETE FROM warnings WHERE user_id = ?", (user_id,)
        )
        await db.commit()
        return cursor.rowcount
    finally:
        await db.close()


# -- Config helpers ----------------------------------------------------------

async def get_config(key: str) -> str | None:
    db = await get_db()
    try:
        cursor = await db.execute(
            "SELECT value FROM config WHERE key = ?", (key,)
        )
        row = await cursor.fetchone()
        return row["value"] if row else None
    finally:
        await db.close()


async def set_config(key: str, value: str) -> None:
    db = await get_db()
    try:
        await db.execute(
            "INSERT OR REPLACE INTO config (key, value) VALUES (?, ?)",
            (key, value),
        )
        await db.commit()
    finally:
        await db.close()


# -- XP helpers --------------------------------------------------------------

async def add_xp(user_id: int, amount: int) -> tuple[int, int]:
    """Add XP and return (new_xp, new_level). Level formula: level = xp // 100."""
    db = await get_db()
    try:
        await db.execute(
            "INSERT INTO xp (user_id, xp, level, last_message) "
            "VALUES (?, ?, 0, CURRENT_TIMESTAMP) "
            "ON CONFLICT(user_id) DO UPDATE SET "
            "xp = xp + ?, last_message = CURRENT_TIMESTAMP",
            (user_id, amount, amount),
        )
        cursor = await db.execute("SELECT xp FROM xp WHERE user_id = ?", (user_id,))
        row = await cursor.fetchone()
        new_xp = row[0]
        new_level = new_xp // 100
        await db.execute(
            "UPDATE xp SET level = ? WHERE user_id = ?", (new_level, user_id)
        )
        await db.commit()
        return new_xp, new_level
    finally:
        await db.close()


async def get_leaderboard(limit: int = 10) -> list[dict]:
    db = await get_db()
    try:
        cursor = await db.execute(
            "SELECT user_id, xp, level FROM xp ORDER BY xp DESC LIMIT ?", (limit,)
        )
        rows = await cursor.fetchall()
        return [dict(r) for r in rows]
    finally:
        await db.close()


async def get_user_xp(user_id: int) -> dict | None:
    db = await get_db()
    try:
        cursor = await db.execute(
            "SELECT user_id, xp, level FROM xp WHERE user_id = ?", (user_id,)
        )
        row = await cursor.fetchone()
        return dict(row) if row else None
    finally:
        await db.close()


# -- Reminder helpers --------------------------------------------------------

async def add_reminder(user_id: int, channel_id: int, message: str, remind_at: str) -> int:
    db = await get_db()
    try:
        cursor = await db.execute(
            "INSERT INTO reminders (user_id, channel_id, message, remind_at) VALUES (?, ?, ?, ?)",
            (user_id, channel_id, message, remind_at),
        )
        await db.commit()
        return cursor.lastrowid
    finally:
        await db.close()


async def get_due_reminders() -> list[dict]:
    db = await get_db()
    try:
        cursor = await db.execute(
            "SELECT * FROM reminders WHERE remind_at <= CURRENT_TIMESTAMP"
        )
        rows = await cursor.fetchall()
        return [dict(r) for r in rows]
    finally:
        await db.close()


async def delete_reminder(reminder_id: int) -> None:
    db = await get_db()
    try:
        await db.execute("DELETE FROM reminders WHERE id = ?", (reminder_id,))
        await db.commit()
    finally:
        await db.close()


# -- AFK helpers -------------------------------------------------------------

async def set_afk(user_id: int, message: str = "AFK") -> None:
    db = await get_db()
    try:
        await db.execute(
            "INSERT OR REPLACE INTO afk (user_id, message) VALUES (?, ?)",
            (user_id, message),
        )
        await db.commit()
    finally:
        await db.close()


async def get_afk(user_id: int) -> str | None:
    db = await get_db()
    try:
        cursor = await db.execute(
            "SELECT message FROM afk WHERE user_id = ?", (user_id,)
        )
        row = await cursor.fetchone()
        return row["message"] if row else None
    finally:
        await db.close()


async def clear_afk(user_id: int) -> bool:
    db = await get_db()
    try:
        cursor = await db.execute("DELETE FROM afk WHERE user_id = ?", (user_id,))
        await db.commit()
        return cursor.rowcount > 0
    finally:
        await db.close()


# -- Starboard helpers -------------------------------------------------------

async def get_starboard_entry(message_id: int) -> dict | None:
    db = await get_db()
    try:
        cursor = await db.execute(
            "SELECT * FROM starboard WHERE message_id = ?", (message_id,)
        )
        row = await cursor.fetchone()
        return dict(row) if row else None
    finally:
        await db.close()


async def upsert_starboard(message_id: int, starboard_message_id: int, star_count: int) -> None:
    db = await get_db()
    try:
        await db.execute(
            "INSERT INTO starboard (message_id, starboard_message_id, star_count) "
            "VALUES (?, ?, ?) ON CONFLICT(message_id) DO UPDATE SET "
            "starboard_message_id = ?, star_count = ?",
            (message_id, starboard_message_id, star_count, starboard_message_id, star_count),
        )
        await db.commit()
    finally:
        await db.close()


# -- Reaction role helpers ---------------------------------------------------

async def add_reaction_role(message_id: int, emoji: str, role_id: int) -> None:
    db = await get_db()
    try:
        await db.execute(
            "INSERT OR REPLACE INTO reaction_roles (message_id, emoji, role_id) VALUES (?, ?, ?)",
            (message_id, emoji, role_id),
        )
        await db.commit()
    finally:
        await db.close()


async def get_reaction_role(message_id: int, emoji: str) -> int | None:
    db = await get_db()
    try:
        cursor = await db.execute(
            "SELECT role_id FROM reaction_roles WHERE message_id = ? AND emoji = ?",
            (message_id, emoji),
        )
        row = await cursor.fetchone()
        return row["role_id"] if row else None
    finally:
        await db.close()


async def get_reaction_roles_for_message(message_id: int) -> list[dict]:
    db = await get_db()
    try:
        cursor = await db.execute(
            "SELECT * FROM reaction_roles WHERE message_id = ?", (message_id,)
        )
        rows = await cursor.fetchall()
        return [dict(r) for r in rows]
    finally:
        await db.close()
