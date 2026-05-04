"""
Supervisor -- spawns and monitors all sub-bots as child processes.

Usage:
    python -m supervisor.manager

Each bot runs in its own subprocess. The supervisor:
  - Starts all bots on launch
  - Monitors heartbeats (process alive checks)
  - Auto-restarts crashed bots with exponential backoff
  - Logs all lifecycle events
  - Gracefully shuts down on SIGINT/SIGTERM
"""

import asyncio
import json
import sys
import os
import signal
import time
import logging

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from shared.logging_setup import setup_logging

log = setup_logging("supervisor")

BOT_CONFIGS = [
    {"name": "core-bot", "module": "bots.core.main"},
    {"name": "engagement-bot", "module": "bots.engagement.main"},
    {"name": "utility-bot", "module": "bots.utility.main"},
    {"name": "admin-bot", "module": "bots.admin.main"},
]

MAX_RESTART_DELAY = 300  # 5 minutes max backoff
BASE_RESTART_DELAY = 5   # start at 5 seconds
STATUS_FILE = os.path.join(os.path.dirname(__file__), "..", "supervisor_status.json")


class BotProcess:
    """Tracks a single bot subprocess."""

    def __init__(self, name: str, module: str):
        self.name = name
        self.module = module
        self.process: asyncio.subprocess.Process | None = None
        self.restart_count = 0
        self.last_start: float = 0
        self.running = False

    @property
    def restart_delay(self) -> float:
        """Exponential backoff: 5, 10, 20, 40, ... capped at 300s."""
        delay = BASE_RESTART_DELAY * (2 ** min(self.restart_count, 6))
        return min(delay, MAX_RESTART_DELAY)

    async def start(self):
        """Spawn the bot as a subprocess."""
        self.last_start = time.time()
        self.running = True
        self.process = await asyncio.create_subprocess_exec(
            sys.executable, "-m", self.module,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            cwd=os.path.abspath(os.path.join(os.path.dirname(__file__), "..")),
        )
        log.info("[%s] Started (PID %d)", self.name, self.process.pid)

    async def stop(self):
        """Gracefully terminate the subprocess."""
        self.running = False
        if self.process and self.process.returncode is None:
            log.info("[%s] Stopping (PID %d)...", self.name, self.process.pid)
            self.process.terminate()
            try:
                await asyncio.wait_for(self.process.wait(), timeout=10)
            except asyncio.TimeoutError:
                log.warning("[%s] Did not stop gracefully, killing.", self.name)
                self.process.kill()
                await self.process.wait()
            log.info("[%s] Stopped.", self.name)

    async def wait_and_restart(self):
        """Wait for process exit, then restart with backoff."""
        if not self.process:
            return

        returncode = await self.process.wait()

        # Read any stderr output for debugging
        if self.process.stderr:
            stderr = await self.process.stderr.read()
            if stderr:
                log.error("[%s] stderr:\n%s", self.name, stderr.decode(errors="replace")[-500:])

        if not self.running:
            return  # intentional shutdown

        uptime = time.time() - self.last_start
        if uptime > 60:
            self.restart_count = 0  # reset backoff if it ran for > 1 min

        self.restart_count += 1
        delay = self.restart_delay

        log.warning(
            "[%s] Exited with code %d (uptime %.0fs). Restarting in %.0fs (attempt #%d)...",
            self.name, returncode, uptime, delay, self.restart_count,
        )

        await asyncio.sleep(delay)

        if self.running:  # might have been stopped during sleep
            await self.start()
            asyncio.create_task(self.wait_and_restart())


class Supervisor:
    """Manages all bot subprocesses."""

    def __init__(self):
        self.bots: list[BotProcess] = []
        self.shutdown_event = asyncio.Event()

    async def start_all(self):
        """Start all configured bots."""
        for cfg in BOT_CONFIGS:
            bp = BotProcess(cfg["name"], cfg["module"])
            self.bots.append(bp)
            await bp.start()
            asyncio.create_task(bp.wait_and_restart())
        log.info("All %d bots started.", len(self.bots))

    async def stop_all(self):
        """Stop all bots gracefully."""
        log.info("Shutting down all bots...")
        tasks = [bp.stop() for bp in self.bots]
        await asyncio.gather(*tasks)
        log.info("All bots stopped.")

    async def status(self) -> list[dict]:
        """Return status of all bots."""
        result = []
        for bp in self.bots:
            alive = bp.process and bp.process.returncode is None
            result.append({
                "name": bp.name,
                "pid": bp.process.pid if bp.process else None,
                "alive": alive,
                "restarts": bp.restart_count,
                "uptime": time.time() - bp.last_start if alive else 0,
            })
        return result

    async def write_status_file(self):
        """Write current status to a JSON file for other processes to read."""
        statuses = await self.status()
        payload = {
            "supervisor_pid": os.getpid(),
            "supervisor_uptime": time.time() - self.start_time,
            "updated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "bots": statuses,
        }
        try:
            with open(STATUS_FILE, "w") as f:
                json.dump(payload, f, indent=2)
        except OSError:
            log.warning("Failed to write status file")

    async def run(self):
        """Main loop -- start bots and wait for shutdown signal."""
        self.start_time = time.time()
        await self.start_all()

        # Print status and write status file every 60 seconds
        while not self.shutdown_event.is_set():
            try:
                await asyncio.wait_for(
                    self.shutdown_event.wait(), timeout=60
                )
            except asyncio.TimeoutError:
                statuses = await self.status()
                for s in statuses:
                    status_str = "UP" if s["alive"] else "DOWN"
                    log.info(
                        "[%s] %s | PID: %s | Restarts: %d | Uptime: %.0fs",
                        s["name"], status_str, s["pid"], s["restarts"], s["uptime"],
                    )
                await self.write_status_file()

        # Clean up status file on shutdown
        try:
            os.remove(STATUS_FILE)
        except OSError:
            pass
        await self.stop_all()


def main():
    supervisor = Supervisor()

    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)

    # Handle graceful shutdown
    if sys.platform != "win32":
        for sig in (signal.SIGINT, signal.SIGTERM):
            loop.add_signal_handler(sig, lambda: supervisor.shutdown_event.set())
    else:
        # Windows: use signal handler
        def _win_handler(signum, frame):
            supervisor.shutdown_event.set()
        signal.signal(signal.SIGINT, _win_handler)
        signal.signal(signal.SIGTERM, _win_handler)

    try:
        loop.run_until_complete(supervisor.run())
    except KeyboardInterrupt:
        loop.run_until_complete(supervisor.stop_all())
    finally:
        loop.close()


if __name__ == "__main__":
    main()
