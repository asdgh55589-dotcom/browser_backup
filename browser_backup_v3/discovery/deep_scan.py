"""
discovery/deep_scan.py — Multi-phase deep scanner.

Zero-data-loss philosophy: We would rather spend 10 minutes scanning and find
every byte than miss a single profile directory.

Phase 1 — Template paths (milliseconds)
    Check every known standard / snap / flatpak / legacy path template.

Phase 2 — XDG environment variables
    Respect XDG_CONFIG_HOME, XDG_DATA_HOME, XDG_CACHE_HOME overrides.

Phase 3 — Dynamic Snap enumeration
    Walk ~/snap/* and probe sub-paths with browser-specific hints.

Phase 4 — Dynamic Flatpak enumeration
    Walk ~/.var/app/* and probe sub-paths with App-ID hints.

Phase 5 — /proc live-process inspection
    Read /proc/PID/cmdline and /proc/PID/environ of running browser
    processes to find --user-data-dir overrides and custom envs.

Phase 6 — AppImage / portable installs
    Search $PATH entries and known AppImage directories for markers.

Phase 7 — find-based filesystem search
    Use the `find` command with browser-specific marker files at
    configurable depth. This is the "catch-everything" phase.

Phase 8 — Full HOME traversal (opt-in, very slow)
    Walk every directory in HOME checking for marker files.
    Only activated when --deep-scan-full is passed.
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import threading
import time
from pathlib import Path
from typing import Iterator

from browsers.base import BrowserAdapter, DiscoveredRoot
from config import (
    INSTALL_STANDARD, INSTALL_SNAP, INSTALL_FLATPAK,
    INSTALL_APPIMAGE, INSTALL_UNKNOWN,
)
from logger import get_logger

log = get_logger()

HOME = Path.home()


# ─────────────────────────────────────────────────────────────────────────────
# Helpers
# ─────────────────────────────────────────────────────────────────────────────

def _resolved(p: Path) -> Path | None:
    try:
        return p.resolve()
    except OSError:
        return None


def _make_root(path: Path, install_type: str, browser_key: str) -> DiscoveredRoot:
    try:
        rel = path.relative_to(HOME)
    except ValueError:
        rel = path
    return DiscoveredRoot(path=path, install_type=install_type,
                          rel_to_home=rel, browser_key=browser_key)


def _is_dir(p: Path) -> bool:
    try:
        return p.is_dir()
    except OSError:
        return False


def _markers_match(root: Path, markers: list[str]) -> bool:
    """Return True if *any* of the marker paths exist under root."""
    if not markers:
        return True
    for marker in markers:
        candidate = root / marker
        try:
            if candidate.exists():
                return True
        except OSError:
            pass
    return False


# ─────────────────────────────────────────────────────────────────────────────
# DeepScanner
# ─────────────────────────────────────────────────────────────────────────────

class DeepScanner:
    """
    Multi-phase deep scanner for a single browser adapter.
    Thread-safe; results are deduplicated by resolved path.
    """

    def __init__(
        self,
        adapter:        type,           # BrowserAdapter subclass
        max_depth:      int   = 10,
        timeout:        float = 120.0,  # seconds per find invocation
        full_traversal: bool  = False,  # Phase 8 (very slow)
        progress_cb     = None,         # optional callable(phase_name)
    ) -> None:
        self._adapter     = adapter
        self._max_depth   = max_depth
        self._timeout     = timeout
        self._full        = full_traversal
        self._progress_cb = progress_cb
        self._found: list[DiscoveredRoot] = []
        self._seen:  set[Path]            = set()
        self._lock = threading.Lock()

    # ── Public ────────────────────────────────────────────────────────────────

    def scan(self) -> list[DiscoveredRoot]:
        """Run all phases and return deduplicated DiscoveredRoot list."""
        t0 = time.monotonic()
        key = self._adapter.key

        self._phase("Template paths",      self._phase1_templates)
        self._phase("XDG environment",     self._phase2_xdg)
        self._phase("Snap enumeration",    self._phase3_snap)
        self._phase("Flatpak enumeration", self._phase4_flatpak)
        self._phase("/proc inspection",    self._phase5_proc)
        self._phase("AppImage search",     self._phase6_appimage)
        self._phase("Filesystem find",     self._phase7_find)
        if self._full:
            self._phase("Full HOME traversal", self._phase8_full_home)

        elapsed = time.monotonic() - t0
        log.info(
            "[%s] Deep scan complete in %.1fs — %d root(s) found",
            key, elapsed, len(self._found),
        )
        return self._found

    # ── Internal helpers ──────────────────────────────────────────────────────

    def _phase(self, name: str, fn) -> None:
        if self._progress_cb:
            try:
                self._progress_cb(name)
            except Exception:
                pass
        log.debug("[%s] Phase: %s", self._adapter.key, name)
        try:
            fn()
        except Exception as exc:
            log.debug("[%s] Phase '%s' error: %s", self._adapter.key, name, exc)

    def _add(self, path: Path, install_type: str) -> bool:
        """Add a root if it exists and hasn't been seen. Returns True if added."""
        if not _is_dir(path):
            return False
        resolved = _resolved(path)
        if resolved is None:
            return False
        with self._lock:
            if resolved in self._seen:
                return False
            if not _markers_match(path, self._adapter.fs_markers):
                return False
            self._seen.add(resolved)
            root = _make_root(path, install_type, self._adapter.key)
            self._found.append(root)
            log.debug("[%s] Found: %s [%s]", self._adapter.key, path, install_type)
            return True

    # ── Phase 1: template paths ────────────────────────────────────────────

    def _phase1_templates(self) -> None:
        for rel, install_type in self._adapter.all_path_templates():
            self._add(HOME / rel, install_type)

    # ── Phase 2: XDG environment variables ────────────────────────────────

    def _phase2_xdg(self) -> None:
        # XDG_CONFIG_HOME — default ~/.config
        xdg_config = Path(os.environ.get("XDG_CONFIG_HOME", HOME / ".config"))
        xdg_data   = Path(os.environ.get("XDG_DATA_HOME",   HOME / ".local/share"))

        # Build candidate dirs by stripping the ~/.config prefix from templates
        for template, install_type in self._adapter.all_path_templates():
            if install_type != INSTALL_STANDARD:
                continue
            p = Path(template)
            # Re-root under XDG_CONFIG_HOME / XDG_DATA_HOME if applicable
            for base in (xdg_config, xdg_data):
                parts = p.parts
                if len(parts) > 1:
                    candidate = base / Path(*parts[1:])  # strip .config prefix
                    self._add(candidate, INSTALL_STANDARD)

    # ── Phase 3: dynamic Snap enumeration ─────────────────────────────────

    def _phase3_snap(self) -> None:
        snap_base = HOME / "snap"
        if not _is_dir(snap_base):
            return
        hints = [h.lower() for h in self._adapter.snap_hints]
        if not hints:
            return

        _SNAP_SUBPATHS = [
            "current",
            "common",
            "current/.config",
            "current/.mozilla",
            "current/.local/share",
            "common/.config",
            "common/.mozilla",
        ]

        try:
            for entry in snap_base.iterdir():
                if not entry.is_dir():
                    continue
                name = entry.name.lower()
                if not any(h in name for h in hints):
                    continue
                # Try each revision number in addition to current/common
                try:
                    for rev in entry.iterdir():
                        if not rev.is_dir():
                            continue
                        # Revision dirs are numeric or "current"/"common"
                        self._probe_subpaths(rev, INSTALL_SNAP, [
                            "", ".config", ".mozilla", ".local/share",
                        ])
                except OSError:
                    pass
                # Also try known sub-paths from templates
                for sub in _SNAP_SUBPATHS:
                    self._add(entry / sub, INSTALL_SNAP)
        except OSError:
            pass

    # ── Phase 4: dynamic Flatpak enumeration ──────────────────────────────

    def _phase4_flatpak(self) -> None:
        flatpak_base = HOME / ".var" / "app"
        if not _is_dir(flatpak_base):
            return
        hints = [h.lower() for h in self._adapter.flatpak_hints]
        if not hints:
            return

        _FP_SUBPATHS = ["config", "data", "data/.mozilla", "data/.local/share"]

        try:
            for entry in flatpak_base.iterdir():
                if not entry.is_dir():
                    continue
                name = entry.name.lower()
                if not any(h in name for h in hints):
                    continue
                self._probe_subpaths(entry, INSTALL_FLATPAK, _FP_SUBPATHS)
        except OSError:
            pass

    def _probe_subpaths(
        self, base: Path, install_type: str, subpaths: list[str]
    ) -> None:
        """Try each sub-path under base and add valid roots."""
        for sub in subpaths:
            p = (base / sub) if sub else base
            self._add(p, install_type)

    # ── Phase 5: /proc live-process inspection ─────────────────────────────

    def _phase5_proc(self) -> None:
        proc_dir = Path("/proc")
        if not proc_dir.exists():
            return
        process_names_set = {n.lower() for n in self._adapter.process_names}

        try:
            for entry in proc_dir.iterdir():
                if not entry.name.isdigit():
                    continue
                pid_dir = entry
                # Check process name
                comm_file = pid_dir / "comm"
                try:
                    comm = comm_file.read_text(encoding="utf-8", errors="replace").strip().lower()
                    if not any(pn in comm for pn in process_names_set):
                        continue
                except OSError:
                    continue

                # Read cmdline for --user-data-dir
                self._inspect_proc_cmdline(pid_dir)
                # Read environ for CHROME_USER_DATA_DIR and similar
                self._inspect_proc_environ(pid_dir)
        except OSError:
            pass

    def _inspect_proc_cmdline(self, pid_dir: Path) -> None:
        try:
            raw = (pid_dir / "cmdline").read_bytes()
            args = raw.split(b"\x00")
            for arg in args:
                arg_str = arg.decode("utf-8", errors="replace")
                if arg_str.startswith("--user-data-dir="):
                    udd = Path(arg_str.split("=", 1)[1])
                    self._add(udd, INSTALL_UNKNOWN)
                elif arg_str.startswith("--profile-directory="):
                    pass  # profile within user-data-dir, handled elsewhere
        except OSError:
            pass

    def _inspect_proc_environ(self, pid_dir: Path) -> None:
        try:
            raw = (pid_dir / "environ").read_bytes()
            env_pairs = raw.split(b"\x00")
            for pair in env_pairs:
                s = pair.decode("utf-8", errors="replace")
                for var in ("CHROME_USER_DATA_DIR", "CHROMIUM_USER_DATA_DIR",
                            "BROWSER_DATA_DIR", "MOZ_USER_DIR"):
                    if s.startswith(var + "="):
                        p = Path(s.split("=", 1)[1])
                        self._add(p, INSTALL_UNKNOWN)
        except OSError:
            pass

    # ── Phase 6: AppImage / portable installs ─────────────────────────────

    def _phase6_appimage(self) -> None:
        # Check known AppImage data paths from adapter
        for rel, install_type in self._adapter.all_path_templates():
            if install_type == INSTALL_APPIMAGE:
                self._add(HOME / rel, INSTALL_APPIMAGE)

        # Also search $HOME/Applications, $HOME/bin, $HOME/.local/bin
        appimage_hints = [HOME / "Applications", HOME / ".local" / "bin",
                          HOME / "bin", HOME / ".appimages"]
        for adir in appimage_hints:
            if not _is_dir(adir):
                continue
            # We don't extract AppImages; instead look for their data dirs nearby
            try:
                for f in adir.iterdir():
                    if f.suffix in (".AppImage", ".appimage"):
                        name_lower = f.stem.lower()
                        hints = [h.lower() for h in self._adapter.snap_hints]
                        if any(h in name_lower for h in hints):
                            # Data is often in ~/.config/<appname>
                            data_guess = HOME / ".config" / f.stem
                            self._add(data_guess, INSTALL_APPIMAGE)
            except OSError:
                pass

    # ── Phase 7: find-based filesystem search ─────────────────────────────

    def _phase7_find(self) -> None:
        markers = self._adapter.fs_markers
        if not markers:
            return

        # Build a set of candidate roots by finding marker files
        found_paths: set[Path] = set()
        for marker in markers:
            marker_name = Path(marker).name
            marker_parts = Path(marker).parts
            depth = self._max_depth + len(marker_parts)

            try:
                result = subprocess.run(
                    [
                        "find", str(HOME),
                        "-maxdepth", str(depth),
                        "-name", marker_name,
                        "-not", "-path", "*/proc/*",
                        "-not", "-path", "*/sys/*",
                        "-not", "-path", "*/dev/*",
                        "-not", "-path", "*/.cache/mesa_shader_cache/*",
                        "-not", "-path", "*/tmp/*",
                    ],
                    capture_output=True,
                    text=True,
                    timeout=self._timeout,
                )
                for line in result.stdout.splitlines():
                    p = Path(line.strip())
                    # Walk up to the expected root level
                    root = p
                    for _ in marker_parts:
                        root = root.parent
                    if _is_dir(root) and root != HOME:
                        found_paths.add(root)
            except (subprocess.TimeoutExpired, FileNotFoundError, OSError) as exc:
                log.debug("[%s] find error: %s", self._adapter.key, exc)

        for p in found_paths:
            self._add(p, INSTALL_UNKNOWN)

    # ── Phase 8: full HOME traversal (opt-in) ─────────────────────────────

    def _phase8_full_home(self) -> None:
        """Recursively walk HOME — very slow, last resort."""
        log.info("[%s] Starting full HOME traversal (this may take minutes)…",
                 self._adapter.key)
        markers_set = set(self._adapter.fs_markers)
        self._walk_dir(HOME, depth=0, max_depth=self._max_depth + 4,
                       markers=markers_set)

    def _walk_dir(
        self, directory: Path, depth: int, max_depth: int,
        markers: set[str],
    ) -> None:
        if depth > max_depth:
            return
        try:
            entries = list(directory.iterdir())
        except OSError:
            return

        # Check if this directory is a browser root
        for marker in markers:
            if (directory / marker).exists():
                self._add(directory, INSTALL_UNKNOWN)
                # Don't descend into confirmed roots
                return

        # Skip huge irrelevant dirs
        _SKIP = {".cache", ".cargo", ".rustup", ".npm", "node_modules",
                 ".git", "__pycache__", ".local/lib", "proc", "sys", "dev"}
        dir_name = directory.name
        if dir_name in _SKIP or dir_name.startswith(".cache"):
            return

        for entry in entries:
            if entry.is_symlink():
                continue
            if entry.is_dir():
                self._walk_dir(entry, depth + 1, max_depth, markers)


# ─────────────────────────────────────────────────────────────────────────────
# Convenience wrapper
# ─────────────────────────────────────────────────────────────────────────────

def deep_scan_browser(
    adapter:        type,
    max_depth:      int   = 10,
    timeout:        float = 120.0,
    full_traversal: bool  = False,
    progress_cb            = None,
) -> list[DiscoveredRoot]:
    """
    Run a full deep scan for a single browser adapter.

    Args:
        adapter:        BrowserAdapter subclass.
        max_depth:      find depth (default 10).
        timeout:        per-find timeout in seconds.
        full_traversal: enable Phase 8 (very slow, comprehensive).
        progress_cb:    optional callable(phase_name) for UI feedback.

    Returns:
        Deduplicated list of DiscoveredRoot instances.
    """
    scanner = DeepScanner(
        adapter        = adapter,
        max_depth      = max_depth,
        timeout        = timeout,
        full_traversal = full_traversal,
        progress_cb    = progress_cb,
    )
    return scanner.scan()
