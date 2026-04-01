"""
browsers/base.py — Abstract base for all browser adapters.

Every supported browser subclasses BrowserAdapter and provides:
  • Metadata (key, display_name, process_names, …)
  • Path templates for all install variants
  • data_files / data_dirs definitions
  • Optional hooks (pre_backup, post_backup)

The deep scanner calls adapter methods; it never hard-codes paths.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from pathlib import Path
from typing import ClassVar


# ─────────────────────────────────────────────────────────────────────────────
# DataItemDef — definition of one file/dir inside a browser profile
# ─────────────────────────────────────────────────────────────────────────────

@dataclass
class DataItemDef:
    """
    Describes a single file or directory within a browser profile.

    rel_path  : Path relative to the profile directory.
    label     : Human-readable name.
    category  : Must be a key in config.CATEGORIES.
    is_sqlite : Whether to run PRAGMA integrity_check on this file.
    is_dir    : True if this entry is a directory (not a file).
    optional  : True if the file may legitimately be absent.
    sensitive : Override SENSITIVE_CATEGORIES lookup (None = auto).
    """
    rel_path:  str
    label:     str
    category:  str
    is_sqlite: bool = False
    is_dir:    bool = False
    optional:  bool = True
    sensitive: bool | None = None


# ─────────────────────────────────────────────────────────────────────────────
# DiscoveredRoot — a confirmed data root on disk
# ─────────────────────────────────────────────────────────────────────────────

@dataclass
class DiscoveredRoot:
    """A confirmed browser data root found on the filesystem."""
    path:         Path
    install_type: str
    rel_to_home:  Path
    browser_key:  str = ""

    def __str__(self) -> str:
        return f"{self.path}  [{self.install_type}]"


# ─────────────────────────────────────────────────────────────────────────────
# Abstract BrowserAdapter
# ─────────────────────────────────────────────────────────────────────────────

class BrowserAdapter(ABC):
    """Abstract base class for all browser adapters."""

    # ── Class-level metadata (override in subclasses) ────────────────────────
    key:          ClassVar[str]        = ""
    display_name: ClassVar[str]        = ""
    emoji:        ClassVar[str]        = "🌐"
    process_names: ClassVar[list[str]] = []

    # Path templates relative to HOME — override per install type
    standard_paths: ClassVar[list[str]] = []
    snap_paths:     ClassVar[list[str]] = []
    flatpak_paths:  ClassVar[list[str]] = []
    legacy_paths:   ClassVar[list[str]] = []
    appimage_paths: ClassVar[list[str]] = []   # hints for AppImage discovery

    # Firefox-style profile discovery (reads profiles.ini)
    is_firefox_like: ClassVar[bool] = False

    # Profile sub-directory names for Chromium-based browsers
    # (empty for Firefox-like; profiles are found via profiles.ini)
    profile_dirs: ClassVar[list[str]] = []

    # Snap package name hints for dynamic discovery
    snap_hints:    ClassVar[list[str]] = []
    # Flatpak App-ID hints for dynamic discovery
    flatpak_hints: ClassVar[list[str]] = []

    # Filesystem marker files that confirm a directory is this browser's root
    fs_markers: ClassVar[list[str]] = []

    # ── Data item definitions ────────────────────────────────────────────────
    data_files: ClassVar[list[DataItemDef]] = []
    data_dirs:  ClassVar[list[DataItemDef]] = []

    # ── Hooks (optional override) ────────────────────────────────────────────

    def pre_backup_hook(self) -> None:
        """Called just before backup starts for this browser."""

    def post_backup_hook(self, archive_path: Path) -> None:
        """Called after backup completes for this browser."""

    def pre_restore_hook(self) -> None:
        """Called just before restore starts for this browser."""

    def post_restore_hook(self) -> None:
        """Called after restore completes. Good place to repair configs."""

    # ── Path enumeration helpers ─────────────────────────────────────────────

    @classmethod
    def all_path_templates(cls) -> list[tuple[str, str]]:
        """
        Return all path templates as (relative_path, install_type) pairs.
        Standard → Snap → Flatpak → Legacy → AppImage.
        """
        from config import (
            INSTALL_STANDARD, INSTALL_SNAP,
            INSTALL_FLATPAK, INSTALL_UNKNOWN, INSTALL_APPIMAGE,
        )
        out: list[tuple[str, str]] = []
        for p in cls.standard_paths:
            out.append((p, INSTALL_STANDARD))
        for p in cls.snap_paths:
            out.append((p, INSTALL_SNAP))
        for p in cls.flatpak_paths:
            out.append((p, INSTALL_FLATPAK))
        for p in cls.legacy_paths:
            out.append((p, INSTALL_UNKNOWN))
        for p in cls.appimage_paths:
            out.append((p, INSTALL_APPIMAGE))
        return out

    @classmethod
    def all_definitions(cls) -> list[DataItemDef]:
        """Return flat list of all file + dir definitions."""
        return list(cls.data_files) + list(cls.data_dirs)
