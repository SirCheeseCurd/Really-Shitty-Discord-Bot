import aiosqlite
from bot.config import DB_PATH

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
"""


async def get_db() -> aiosqlite.Connection:
    """Return a connection with WAL mode and busy timeout."""
    db = await aiosqlite.connect(DB_PATH)
    db.row_factory = aiosqlite.Row
    await db.execute("PRAGMA journal_mode=WAL")
    await db.execute("PRAGMA busy_timeout=5000")
    return db


async def init_db() -> None:
    """Create tables if they don't exist."""
    db = await get_db()
    try:
        await db.executescript(_SCHEMA)
        await db.commit()
    finally:
        await db.close()


# -- Ticket helpers ----------------------------------------------------------

async def get_next_ticket_number() -> str:
    """Return the next ticket number like '0001', '0002', etc."""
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
    """Insert a new ticket and return its row ID."""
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
    """Mark a ticket as closed. Returns True if a ticket was found."""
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
    """Return the open ticket for a user, or None."""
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
    """Insert a warning and return its row ID."""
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
    """Return all warnings for a user."""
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
    """Delete all warnings for a user. Returns count deleted."""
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
