"""
core/process_check.py — Detect whether a browser is currently running.
Falls back gracefully: psutil → pgrep → /proc scan.
"""
from __future__ import annotations

import subprocess
from pathlib import Path

from logger import get_logger

log = get_logger()

try:
    import psutil
    _PSUTIL = True
except ImportError:
    psutil = None
    _PSUTIL = False


def is_running(adapter: type) -> bool:
    """Return True if any process matching adapter.process_names is running."""
    names = set(adapter.process_names)
    if _PSUTIL:
        try:
            for proc in psutil.process_iter(["name", "exe"]):
                try:
                    pname = (proc.info.get("name") or "").lower()
                    pexe  = Path(proc.info.get("exe") or "a").name.lower()
                    if pname in names or pexe in names:
                        return True
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    continue
            return False
        except Exception:
            pass
    # pgrep fallback
    for name in names:
        try:
            r = subprocess.run(["pgrep", "-x", name], capture_output=True, timeout=5)
            if r.returncode == 0:
                return True
        except (FileNotFoundError, subprocess.TimeoutExpired):
            pass
    # /proc scan
    proc = Path("/proc")
    if proc.exists():
        try:
            for entry in proc.iterdir():
                if not entry.name.isdigit():
                    continue
                try:
                    comm = (entry / "comm").read_text(errors="replace").strip().lower()
                    if comm in names:
                        return True
                except OSError:
                    pass
        except OSError:
            pass
    return False


def warn_if_running(adapter: type) -> bool:
    """Log a warning if the browser is running. Returns True if running."""
    if is_running(adapter):
        log.warning(
            "⚠  %s appears to be running.\n"
            "   Profile files may be locked or partially written.\n"
            "   For a clean backup, CLOSE the browser first.",
            adapter.display_name,
        )
        return True
    return False
