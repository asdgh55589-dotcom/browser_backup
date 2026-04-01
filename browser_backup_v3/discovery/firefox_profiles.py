"""
discovery/firefox_profiles.py — Parse profiles.ini and installs.ini to
enumerate all Firefox-family profile directories under a root.

Handles:
  • Standard profiles.ini with IsRelative=1 and IsRelative=0
  • installs.ini (Firefox 72+) for locked default profile
  • Relative and absolute paths
  • Glob fallback for *.default* directories
  • Nested profile roots (some distros)
"""
from __future__ import annotations

import configparser
from pathlib import Path

from logger import get_logger

log = get_logger()


def find_firefox_profiles(root: Path) -> list[tuple[str, Path]]:
    """
    Return (display_name, absolute_path) pairs for all Firefox profiles.

    Args:
        root: Firefox data root (e.g. ~/.mozilla/firefox).

    Returns:
        Deduplicated list of (name, resolved_path) tuples.
    """
    profiles: list[tuple[str, Path]] = []
    seen: set[Path] = set()

    def _add(name: str, path: Path) -> None:
        try:
            resolved = path.resolve()
        except OSError:
            return
        if resolved in seen:
            return
        if path.is_dir():
            seen.add(resolved)
            profiles.append((name, resolved))

    # ── profiles.ini ─────────────────────────────────────────────────────
    ini_path = root / "profiles.ini"
    if ini_path.exists():
        cfg = configparser.ConfigParser(strict=False)
        try:
            cfg.read(ini_path, encoding="utf-8", errors="replace")
        except Exception as exc:
            log.warning("Cannot read profiles.ini at %s: %s", root, exc)

        for section in cfg.sections():
            sl = section.lower()
            if not (sl.startswith("profile") or sl.startswith("install")):
                continue
            path_val = cfg.get(section, "Path", fallback=None)
            if not path_val:
                continue
            is_rel = cfg.get(section, "IsRelative", fallback="1")
            name   = cfg.get(section, "Name", fallback=section)
            full   = (root / path_val) if is_rel.strip() == "1" else Path(path_val)
            _add(name, full)

    # ── installs.ini (Firefox 72+) ────────────────────────────────────────
    inst_path = root / "installs.ini"
    if inst_path.exists():
        cfg2 = configparser.ConfigParser(strict=False)
        try:
            cfg2.read(inst_path, encoding="utf-8", errors="replace")
        except Exception:
            pass
        for section in cfg2.sections():
            path_val = cfg2.get(section, "Default", fallback=None)
            if path_val:
                full = (root / path_val) if not Path(path_val).is_absolute() else Path(path_val)
                _add(f"{section} (default)", full)

    # ── Glob fallbacks ────────────────────────────────────────────────────
    if not profiles:
        log.debug("No profiles.ini entries; falling back to glob at %s", root)
        for pattern in ("*.default*", "*.dev-edition-default*",
                        "????????.*", "*-release"):
            for p in sorted(root.glob(pattern)):
                if p.is_dir():
                    _add(p.name, p)

    # ── Recursive sub-root check ──────────────────────────────────────────
    # Some installs nest the actual firefox root one level deeper
    if not profiles:
        for sub in sorted(root.iterdir()):
            if sub.is_dir() and (sub / "profiles.ini").exists():
                profiles.extend(find_firefox_profiles(sub))

    return profiles
