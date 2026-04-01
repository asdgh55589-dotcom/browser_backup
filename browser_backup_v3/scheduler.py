"""
scheduler.py — cron-based auto-backup scheduler.
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

from logger import get_logger

log = get_logger()

_CRON_MARKER = "# browser_backup_auto"


def install_cron_job(
    schedule:   str  = "0 2 * * *",
    output_dir: Path = Path.home() / "browser_backups",
    browsers:   str  = "",
    categories: str  = "",
) -> bool:
    """
    Install (or update) a crontab entry for automatic daily backup.
    schedule: cron expression (default = 2 AM daily).
    """
    python  = sys.executable
    script  = Path(__file__).resolve().parent / "main.py"
    cmd     = f"{python} {script} backup --output {output_dir}"
    if browsers:
        cmd += f" --browsers {browsers}"
    if categories:
        cmd += f" --categories {categories}"
    cmd += f"  {_CRON_MARKER}"
    new_line = f"{schedule} {cmd}\n"

    try:
        existing = subprocess.run(
            ["crontab", "-l"], capture_output=True, text=True
        ).stdout
    except FileNotFoundError:
        log.error("crontab not found — cron scheduling unavailable.")
        return False

    # Remove old entry
    lines = [l for l in existing.splitlines(keepends=True)
             if _CRON_MARKER not in l]
    lines.append(new_line)

    try:
        proc = subprocess.run(["crontab", "-"], input="".join(lines),
                               text=True, capture_output=True)
        if proc.returncode == 0:
            log.info("Cron job installed: %s", new_line.strip())
            return True
        log.error("crontab write failed: %s", proc.stderr)
        return False
    except Exception as exc:
        log.error("Scheduler error: %s", exc)
        return False


def remove_cron_job() -> bool:
    """Remove the browser_backup cron entry."""
    try:
        existing = subprocess.run(
            ["crontab", "-l"], capture_output=True, text=True
        ).stdout
        lines = [l for l in existing.splitlines(keepends=True)
                 if _CRON_MARKER not in l]
        subprocess.run(["crontab", "-"], input="".join(lines), text=True)
        log.info("Cron job removed.")
        return True
    except Exception as exc:
        log.error("Could not remove cron job: %s", exc)
        return False


def show_cron_status() -> str:
    """Return the current cron entry or an empty string."""
    try:
        out = subprocess.run(
            ["crontab", "-l"], capture_output=True, text=True
        ).stdout
        for line in out.splitlines():
            if _CRON_MARKER in line:
                return line.strip()
    except Exception:
        pass
    return ""
