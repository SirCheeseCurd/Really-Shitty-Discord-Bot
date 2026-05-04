"""Input validation and rate-limiting utilities."""

import time
from collections import defaultdict

# -- Max input lengths -------------------------------------------------------
MAX_REASON_LENGTH = 500
MAX_MESSAGE_LENGTH = 1000
MAX_AFK_LENGTH = 200
MAX_EMBED_FIELD_LENGTH = 1024
MAX_ANNOUNCEMENT_LENGTH = 2000


def truncate(text: str, limit: int) -> str:
    """Truncate text to *limit* characters, appending '…' if trimmed."""
    if len(text) <= limit:
        return text
    return text[: limit - 1] + "…"


def validate_length(text: str, limit: int, field_name: str = "Input") -> str | None:
    """Return an error message if *text* exceeds *limit*, else None."""
    if len(text) > limit:
        return f"{field_name} is too long ({len(text)}/{limit} characters)."
    return None


# -- Simple per-user cooldown ------------------------------------------------

class Cooldown:
    """Per-user cooldown tracker.

    Usage::

        _cd = Cooldown(seconds=30)

        if remaining := _cd.check(user_id):
            await interaction.response.send_message(
                f"Please wait {remaining:.0f}s before trying again.",
                ephemeral=True,
            )
            return
        _cd.trigger(user_id)
    """

    def __init__(self, seconds: float):
        self.seconds = seconds
        self._last: dict[int, float] = defaultdict(float)

    def check(self, user_id: int) -> float | None:
        """Return remaining cooldown seconds, or *None* if ready."""
        elapsed = time.monotonic() - self._last[user_id]
        if elapsed < self.seconds:
            return self.seconds - elapsed
        return None

    def trigger(self, user_id: int) -> None:
        """Record that the user just performed the action."""
        self._last[user_id] = time.monotonic()

    def reset(self, user_id: int) -> None:
        """Clear cooldown for a user."""
        self._last.pop(user_id, None)
