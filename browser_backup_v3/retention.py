"""
retention.py — Backup retention policy.
Deletes old archives keeping the N most recent and/or archives newer than D days.
"""
from __future__ import annotations

from datetime import datetime, timedelta
from pathlib import Path

from logger import get_logger

log = get_logger()


def apply_retention_policy(
    output_dir:  Path,
    keep_last:   int = 10,
    keep_days:   int = 30,
    dry_run:     bool = False,
) -> list[Path]:
    """
    Delete archives that are both beyond keep_last AND older than keep_days.
    Both conditions must be true to delete.
    Returns list of deleted (or would-be-deleted) paths.
    """
    archives = sorted(
        output_dir.glob("browser_backup_*.tar.gz*"),
        key=lambda p: p.stat().st_mtime,
        reverse=True,
    )
    cutoff  = datetime.now() - timedelta(days=keep_days)
    deleted: list[Path] = []

    for i, archive in enumerate(archives):
        if i < keep_last:
            continue  # always keep the N most recent
        try:
            mtime = datetime.fromtimestamp(archive.stat().st_mtime)
        except OSError:
            continue
        if mtime >= cutoff:
            continue  # still within the days window
        # Both conditions met — safe to delete
        sidecar = Path(str(archive) + ".sha256")
        if dry_run:
            log.info("[DRY-RUN] Would delete: %s", archive.name)
        else:
            try:
                archive.unlink()
                log.info("Retention: deleted %s", archive.name)
                sidecar.unlink(missing_ok=True)
            except OSError as exc:
                log.warning("Could not delete %s: %s", archive.name, exc)
                continue
        deleted.append(archive)

    if not deleted:
        log.debug("Retention: no archives to remove.")
    return deleted
