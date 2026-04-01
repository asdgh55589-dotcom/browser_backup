"""
core/scanner.py — Build DataItem lists from discovered browser roots.

DataItem is the atomic unit of everything: one file or directory that
can be selectively backed up, verified, and restored.
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from browsers.base import BrowserAdapter, DataItemDef, DiscoveredRoot
from config import CATEGORIES, SENSITIVE_CATEGORIES
from discovery.firefox_profiles import find_firefox_profiles
from logger import get_logger

log = get_logger()
HOME = Path.home()


# ─────────────────────────────────────────────────────────────────────────────
# DataItem dataclass
# ─────────────────────────────────────────────────────────────────────────────

@dataclass
class DataItem:
    """A single discovered file or directory ready to back up or restore."""
    browser:      str
    install_type: str
    profile:      str
    data_type:    str
    category:     str
    path:         Path
    root:         DiscoveredRoot
    rel_to_root:  Path
    rel_to_home:  Path
    is_sqlite:    bool
    is_dir:       bool
    found:        bool
    sensitive:    bool
    size_bytes:   int = 0

    @property
    def size_human(self) -> str:
        if not self.found or self.size_bytes == 0:
            return "—"
        n = float(self.size_bytes)
        for unit in ("B", "KB", "MB", "GB", "TB"):
            if n < 1024:
                return f"{n:.1f} {unit}"
            n /= 1024
        return f"{n:.1f} PB"

    def to_dict(self) -> dict:
        return {
            "browser":      self.browser,
            "install_type": self.install_type,
            "profile":      self.profile,
            "data_type":    self.data_type,
            "category":     self.category,
            "path":         str(self.path),
            "rel_to_home":  str(self.rel_to_home),
            "is_sqlite":    self.is_sqlite,
            "is_dir":       self.is_dir,
            "sensitive":    self.sensitive,
        }


# ─────────────────────────────────────────────────────────────────────────────
# Size helpers
# ─────────────────────────────────────────────────────────────────────────────

def _get_size(path: Path) -> int:
    try:
        if path.is_file():
            return path.stat().st_size
        total = 0
        for child in path.rglob("*"):
            if child.is_file():
                try:
                    total += child.stat().st_size
                except OSError:
                    pass
        return total
    except OSError:
        return 0


def _is_sensitive(defn: DataItemDef) -> bool:
    if defn.sensitive is not None:
        return defn.sensitive
    return defn.category in SENSITIVE_CATEGORIES


# ─────────────────────────────────────────────────────────────────────────────
# Item construction
# ─────────────────────────────────────────────────────────────────────────────

def _make_item(
    browser_key:  str,
    install_type: str,
    profile:      str,
    defn:         DataItemDef,
    profile_dir:  Path,
    root:         DiscoveredRoot,
) -> DataItem:
    abs_path = profile_dir / defn.rel_path
    found    = abs_path.exists()
    try:
        rel_home = abs_path.relative_to(HOME)
    except ValueError:
        rel_home = Path(browser_key) / profile / defn.rel_path

    return DataItem(
        browser      = browser_key,
        install_type = install_type,
        profile      = profile,
        data_type    = defn.label,
        category     = defn.category,
        path         = abs_path,
        root         = root,
        rel_to_root  = Path(defn.rel_path),
        rel_to_home  = rel_home,
        is_sqlite    = defn.is_sqlite and not defn.is_dir,
        is_dir       = defn.is_dir,
        found        = found,
        sensitive    = _is_sensitive(defn),
        size_bytes   = _get_size(abs_path) if found else 0,
    )


# ─────────────────────────────────────────────────────────────────────────────
# Main scan functions
# ─────────────────────────────────────────────────────────────────────────────

def scan_browser(
    adapter: type,
    roots:   list[DiscoveredRoot],
) -> list[DataItem]:
    """
    Scan all roots for an adapter and return DataItems.
    Dispatches to Chromium or Firefox scan logic.
    """
    if adapter.is_firefox_like:
        return _scan_firefox(adapter, roots)
    return _scan_chromium(adapter, roots)


def _scan_chromium(adapter: type, roots: list[DiscoveredRoot]) -> list[DataItem]:
    items: list[DataItem] = []
    for root in roots:
        # Root-level files (Local State, etc.)
        for defn in adapter.data_files:
            root_file = root.path / defn.rel_path
            if defn.rel_path in ("Local State", "..LOCAL STATE") or root_file.exists():
                items.append(_make_item(
                    adapter.key, root.install_type, "__root__",
                    defn, root.path, root,
                ))

        # Profile-level files and dirs
        profile_dirs = _detect_chromium_profiles(root.path, adapter.profile_dirs)
        for profile_name, profile_dir in profile_dirs:
            for defn in adapter.data_files:
                items.append(_make_item(
                    adapter.key, root.install_type, profile_name,
                    defn, profile_dir, root,
                ))
            for defn in adapter.data_dirs:
                items.append(_make_item(
                    adapter.key, root.install_type, profile_name,
                    defn, profile_dir, root,
                ))

    # Deduplicate by absolute path
    return _dedup(items)


def _detect_chromium_profiles(
    root: Path, known_dirs: list[str],
) -> list[tuple[str, Path]]:
    profiles: list[tuple[str, Path]] = []
    seen: set[Path] = set()

    for name in known_dirs:
        p = root / name
        if p.is_dir() and p not in seen:
            seen.add(p)
            profiles.append((name, p))

    # Dynamic discovery — any Profile N or Default beyond static list
    try:
        for entry in sorted(root.iterdir()):
            if not entry.is_dir() or entry in seen:
                continue
            n = entry.name
            if (n.startswith("Profile ") or
                    n in {"Default", "Guest Profile", "System Profile"}):
                seen.add(entry)
                profiles.append((n, entry))
    except OSError:
        pass

    return profiles


def _scan_firefox(adapter: type, roots: list[DiscoveredRoot]) -> list[DataItem]:
    items: list[DataItem] = []
    for root in roots:
        profiles = find_firefox_profiles(root.path)
        if not profiles:
            log.debug("[%s] No profiles at %s", adapter.key, root.path)
            continue
        for profile_name, profile_dir in profiles:
            for defn in adapter.data_files:
                items.append(_make_item(
                    adapter.key, root.install_type, profile_name,
                    defn, profile_dir, root,
                ))
            for defn in adapter.data_dirs:
                items.append(_make_item(
                    adapter.key, root.install_type, profile_name,
                    defn, profile_dir, root,
                ))
    return _dedup(items)


def _dedup(items: list[DataItem]) -> list[DataItem]:
    """Remove duplicate items by absolute path, keeping found > not-found."""
    seen: dict[Path, DataItem] = {}
    for item in items:
        key = item.path
        if key not in seen or (item.found and not seen[key].found):
            seen[key] = item
    return list(seen.values())


# ─────────────────────────────────────────────────────────────────────────────
# Grouping & summary
# ─────────────────────────────────────────────────────────────────────────────

def group_by_category(items: list[DataItem]) -> dict[str, list[DataItem]]:
    """Group found items by category in canonical order."""
    grouped: dict[str, list[DataItem]] = {k: [] for k in CATEGORIES}
    for item in items:
        if item.found and item.category in grouped:
            grouped[item.category].append(item)
    return {k: v for k, v in grouped.items() if v}


def summarise(items: list[DataItem]) -> dict:
    found = [i for i in items if i.found]
    return {
        "total_items":  len(found),
        "total_bytes":  sum(i.size_bytes for i in found),
        "categories":   list(group_by_category(items).keys()),
        "sensitive":    sum(1 for i in found if i.sensitive),
    }
