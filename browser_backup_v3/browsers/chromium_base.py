"""
browsers/chromium_base.py — Shared data items and base adapter for all
Chromium-based browsers (Chrome, Edge, Brave, Opera, Vivaldi).
"""
from __future__ import annotations

from browsers.base import BrowserAdapter, DataItemDef

# ─────────────────────────────────────────────────────────────────────────────
# Shared Chromium profile directories
# ─────────────────────────────────────────────────────────────────────────────

CHROMIUM_PROFILE_DIRS: list[str] = [
    "Default",
    *[f"Profile {i}" for i in range(1, 21)],
    "Guest Profile",
    "System Profile",
    "Crashpad",
]

# ─────────────────────────────────────────────────────────────────────────────
# Chromium filesystem markers (confirm a dir is a Chromium root)
# ─────────────────────────────────────────────────────────────────────────────

CHROMIUM_FS_MARKERS: list[str] = [
    "Default/Preferences",
    "Default/History",
    "Default/Bookmarks",
    "Local State",
]

# ─────────────────────────────────────────────────────────────────────────────
# Chromium DataItemDef lists — files
# ─────────────────────────────────────────────────────────────────────────────

CHROMIUM_FILES: list[DataItemDef] = [
    # Bookmarks
    DataItemDef("Bookmarks",               "Bookmarks",                "bookmarks",        False),
    DataItemDef("Bookmarks.bak",           "Bookmarks Backup",         "bookmarks",        False),
    # History
    DataItemDef("History",                 "Browsing History DB",      "history",          True),
    DataItemDef("Favicons",                "Favicons DB",              "history",          True),
    DataItemDef("Top Sites",               "Top Sites DB",             "history",          True),
    DataItemDef("Visited Links",           "Visited Links",            "history",          False),
    DataItemDef("Shortcuts",               "Search Shortcuts DB",      "history",          True),
    DataItemDef("Network Action Predictor","Network Predictor DB",     "history",          True),
    # Passwords
    DataItemDef("Login Data",              "Passwords DB",             "passwords",        True,  sensitive=True),
    DataItemDef("Login Data For Account",  "Passwords (Account) DB",   "passwords",        True,  sensitive=True),
    DataItemDef("Login Data-journal",      "Passwords Journal",        "passwords",        False, sensitive=True),
    # Cookies
    DataItemDef("Cookies",                 "Cookies DB",               "cookies",          True,  sensitive=True),
    DataItemDef("Network/Cookies",         "Network Cookies DB",       "cookies",          True,  sensitive=True),
    # Settings
    DataItemDef("Preferences",             "User Preferences",         "settings",         False),
    DataItemDef("Secure Preferences",      "Secure Preferences",       "settings",         False),
    DataItemDef("Local State",             "Local State",              "settings",         False),
    DataItemDef("..LOCAL STATE",           "Local State (alt)",        "settings",         False),
    # Autofill
    DataItemDef("Web Data",                "Autofill & Web Data DB",   "autofill",         True),
    DataItemDef("AutofillStrikeDatabase",  "Autofill Strike DB",       "autofill",         True),
    # Certificates / Security
    DataItemDef("TransportSecurity",       "HSTS / Cert Pins",         "certificates",     False, sensitive=True),
    DataItemDef("Trust Tokens",            "Trust Tokens DB",          "certificates",     True,  sensitive=True),
    DataItemDef("Network/SCT Auditing Cache","SCT Audit Cache",        "certificates",     True),
    # Downloads
    DataItemDef("Download Metadata",       "Download Metadata",        "downloads",        True),
    DataItemDef("DownloadMetadata",        "Download Metadata (alt)",  "downloads",        True),
    # Themes
    DataItemDef("Themes/Cached Theme.pak", "Cached Theme",             "themes",           False),
    # Reading List
    DataItemDef("ReadingList",             "Reading List DB",          "reading_list",     True),
    # Tab groups / sessions
    DataItemDef("Sessions/Tabs",           "Open Tabs",                "tab_groups",       False),
    DataItemDef("Sessions/Session_",       "Sessions",                 "pinned_tabs",      False),
    DataItemDef("Current Session",         "Current Session",          "pinned_tabs",      False),
    DataItemDef("Current Tabs",            "Current Tabs",             "pinned_tabs",      False),
    DataItemDef("Last Session",            "Last Session",             "pinned_tabs",      False),
    DataItemDef("Last Tabs",               "Last Tabs",                "pinned_tabs",      False),
    # Payment methods (subset of Web Data — flag separately)
    DataItemDef("Web Data",                "Payment Methods DB",       "payment_methods",  True,  sensitive=True),
    # Search engines
    DataItemDef("Keyword Hash",            "Search Engine Hash",       "search_engines",   False),
    # Spell check
    DataItemDef("Custom Dictionary.txt",   "Custom Dictionary",        "spell_check",      False),
    # Profile picture
    DataItemDef("Google Profile Picture",  "Google Profile Picture",   "profile_picture",  False),
    DataItemDef("Edge Profile Picture",    "Edge Profile Picture",     "profile_picture",  False),
    # Media licenses
    DataItemDef("previews_opt_out.db",     "Previews Opt-out DB",      "media_licenses",   True),
    # Content settings
    DataItemDef("Site Characteristics Database","Site Chars DB",       "content_settings", True),
    DataItemDef("Heavy Ad Intervention",   "Heavy Ad DB",              "content_settings", True),
    # Sync
    DataItemDef("Sync Data/LevelDB",       "Sync LevelDB",             "sync_state",       False, sensitive=True),
    DataItemDef("Sync App Settings",       "Sync App Settings",        "sync_state",       False, sensitive=True),
    # Shortcuts config
    DataItemDef("chrome_shutdown_ms.txt",  "Shutdown Metrics",         "shortcuts",        False),
]

# ─────────────────────────────────────────────────────────────────────────────
# Chromium DataItemDef lists — directories
# ─────────────────────────────────────────────────────────────────────────────

CHROMIUM_DIRS: list[DataItemDef] = [
    DataItemDef("Extensions",                "Extensions",               "extensions",       False, True),
    DataItemDef("Local Extension Settings",  "Extensions Local Storage", "extensions",       False, True),
    DataItemDef("Sync Extension Settings",   "Extensions Sync Storage",  "extensions",       False, True),
    DataItemDef("Extension State",           "Extension State",          "extensions",       False, True),
    DataItemDef("Extension Rules",           "Extension Rules",          "extensions",       False, True),
    DataItemDef("Extension Scripts",         "Extension Scripts",        "extensions",       False, True),
    DataItemDef("IndexedDB",                 "IndexedDB Storage",        "storage",          False, True),
    DataItemDef("Local Storage",             "Local Storage",            "storage",          False, True),
    DataItemDef("Session Storage",           "Session Storage",          "cookies",          False, True),
    DataItemDef("Service Worker",            "Service Workers",          "storage",          False, True),
    DataItemDef("File System",               "File System Storage",      "storage",          False, True),
    DataItemDef("Cache Storage",             "Cache Storage",            "storage",          False, True),
    DataItemDef("Platform Notifications",    "Notifications",            "notifications",    False, True),
    DataItemDef("Themes",                    "Themes Directory",         "themes",           False, True),
    DataItemDef("GCM Store",                 "GCM Push Store",           "storage",          False, True),
    DataItemDef("Avatars",                   "Profile Avatars",          "profile_picture",  False, True),
    DataItemDef("GPUCache",                  "GPU Cache",                "storage",          False, True),
    DataItemDef("Web Applications",          "Web App Data",             "storage",          False, True),
    DataItemDef("Sync Data",                 "Sync Data",                "sync_state",       False, True, sensitive=True),
    DataItemDef("Sessions",                  "Sessions Directory",       "pinned_tabs",      False, True),
    DataItemDef("Tab Groups",                "Tab Groups",               "tab_groups",       False, True),
    DataItemDef("BudgetDatabase",            "Budget DB",                "storage",          False, True),
    DataItemDef("Pepper Data",               "Pepper Plugin Data",       "media_licenses",   False, True),
]

# ─────────────────────────────────────────────────────────────────────────────
# Base Chromium adapter
# ─────────────────────────────────────────────────────────────────────────────

class ChromiumAdapter(BrowserAdapter):
    """Base adapter for all Chromium-based browsers. Subclass and override metadata."""
    is_firefox_like = False
    profile_dirs    = CHROMIUM_PROFILE_DIRS
    fs_markers      = CHROMIUM_FS_MARKERS
    data_files      = CHROMIUM_FILES
    data_dirs       = CHROMIUM_DIRS
