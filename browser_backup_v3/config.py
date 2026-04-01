"""
config.py — Global constants, category registry, and install-type labels.
All browser-specific definitions live in browsers/ adapters.
"""
from __future__ import annotations

TOOL_VERSION   = "3.0.0"
LOG_FILENAME   = "browser_backup.log"
MANIFEST_FILENAME = "manifest.json"
ARCHIVE_PREFIX = "browser_backup"
CATALOG_FILENAME  = "catalog.db"
SETTINGS_FILENAME = "settings.toml"

# ── Install types ────────────────────────────────────────────────────────────
INSTALL_STANDARD = "standard"
INSTALL_SNAP     = "snap"
INSTALL_FLATPAK  = "flatpak"
INSTALL_APPIMAGE = "appimage"
INSTALL_PORTABLE = "portable"
INSTALL_UNKNOWN  = "unknown"

# ── Data categories (canonical order) ───────────────────────────────────────
CATEGORIES: dict[str, str] = {
    "bookmarks":        "Bookmarks",
    "history":          "Browsing History",
    "passwords":        "Saved Passwords",
    "cookies":          "Cookies & Sessions",
    "settings":         "Browser Settings",
    "extensions":       "Extensions & Data",
    "autofill":         "Autofill Data",
    "certificates":     "Security Certificates",
    "storage":          "Local & Web Storage",
    "themes":           "Themes",
    "downloads":        "Download History",
    "reading_list":     "Reading List",
    "tab_groups":       "Tab Groups",
    "pinned_tabs":      "Pinned Tabs",
    "payment_methods":  "Payment Methods",
    "search_engines":   "Search Engines",
    "spell_check":      "Spell Check Dictionary",
    "site_permissions": "Site Permissions",
    "notifications":    "Notification Settings",
    "sync_state":       "Sync State",
    "profile_picture":  "Profile Picture",
    "crash_reports":    "Crash Reports",
    "media_licenses":   "Media Licenses",
    "shortcuts":        "Keyboard Shortcuts",
    "content_settings": "Content Settings",
}

SENSITIVE_CATEGORIES: set[str] = {
    "passwords", "cookies", "certificates",
    "payment_methods", "sync_state",
}

# Categories excluded from --fast mode (large dirs)
LARGE_CATEGORIES: set[str] = {"storage", "crash_reports", "extensions"}

# ── Known browser registry (populated by browsers/__init__.py) ───────────────
# Maps key → BrowserAdapter class; filled at import time.
BROWSER_REGISTRY: dict[str, type] = {}
