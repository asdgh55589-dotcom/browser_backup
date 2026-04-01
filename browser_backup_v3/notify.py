"""
notify.py — Desktop notifications via notify-send or libnotify.
"""
from __future__ import annotations

import subprocess
from pathlib import Path

from logger import get_logger

log = get_logger()


def _notify(title: str, body: str, urgency: str = "normal") -> None:
    try:
        subprocess.run(
            ["notify-send", f"--urgency={urgency}", title, body],
            timeout=5, capture_output=True,
        )
    except (FileNotFoundError, subprocess.TimeoutExpired):
        pass  # notify-send not available — silent fallback


def notify_backup_complete(archive: Path, item_count: int) -> None:
    size_mb = archive.stat().st_size / (1024 ** 2) if archive.exists() else 0
    _notify(
        "Browser Backup Complete",
        f"{item_count} items → {archive.name} ({size_mb:.1f} MB)",
    )


def notify_backup_failed(reason: str) -> None:
    _notify("Browser Backup FAILED", reason, urgency="critical")


def notify_restore_complete(item_count: int) -> None:
    _notify("Browser Restore Complete", f"{item_count} items restored successfully.")


def notify_restore_failed(reason: str) -> None:
    _notify("Browser Restore FAILED", reason, urgency="critical")
