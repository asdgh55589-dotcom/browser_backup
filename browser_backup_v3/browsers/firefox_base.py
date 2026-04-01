"""
browsers/firefox_base.py — Shared data items and base adapter for all
Firefox-based browsers (Firefox, LibreWolf, Waterfox, Tor Browser, Floorp).
"""
from __future__ import annotations

from browsers.base import BrowserAdapter, DataItemDef

FIREFOX_FS_MARKERS: list[str] = [
    "profiles.ini",
    "installs.ini",
]

# ─────────────────────────────────────────────────────────────────────────────
# Firefox DataItemDef — files
# ─────────────────────────────────────────────────────────────────────────────

FIREFOX_FILES: list[DataItemDef] = [
    # Bookmarks & History (shared SQLite)
    DataItemDef("places.sqlite",              "Bookmarks & History DB",   "bookmarks",        True),
    DataItemDef("places.sqlite-wal",          "Bookmarks WAL",            "bookmarks",        False),
    DataItemDef("places.sqlite-shm",          "Bookmarks SHM",            "bookmarks",        False),
    DataItemDef("favicons.sqlite",            "Favicons DB",              "history",          True),
    DataItemDef("favicons.sqlite-wal",        "Favicons WAL",             "history",          False),
    # Bookmark backups dir handled separately
    DataItemDef("bookmarkbackups",            "Bookmark Backups dir",     "bookmarks",        False, True),
    # Passwords
    DataItemDef("logins.json",                "Logins JSON",              "passwords",        False, sensitive=True),
    DataItemDef("key4.db",                    "Password Key DB",          "passwords",        True,  sensitive=True),
    DataItemDef("signons.sqlite",             "Logins DB (legacy)",       "passwords",        True,  sensitive=True),
    DataItemDef("logins-backup.json",         "Logins Backup JSON",       "passwords",        False, sensitive=True),
    # Cookies / Sessions
    DataItemDef("cookies.sqlite",             "Cookies DB",               "cookies",          True,  sensitive=True),
    DataItemDef("cookies.sqlite-wal",         "Cookies WAL",              "cookies",          False, sensitive=True),
    DataItemDef("cookies.sqlite-shm",         "Cookies SHM",              "cookies",          False, sensitive=True),
    DataItemDef("sessionstore.jsonlz4",       "Session Store",            "cookies",          False),
    DataItemDef("sessionCheckpoints.json",    "Session Checkpoints",      "cookies",          False),
    DataItemDef("recovery.jsonlz4",           "Session Recovery",         "cookies",          False),
    DataItemDef("previous.jsonlz4",           "Previous Session",         "cookies",          False),
    # Settings
    DataItemDef("permissions.sqlite",         "Site Permissions DB",      "site_permissions", True),
    DataItemDef("prefs.js",                   "User Preferences",         "settings",         False),
    DataItemDef("user.js",                    "Custom Preferences",       "settings",         False),
    DataItemDef("handlers.json",              "Protocol Handlers",        "settings",         False),
    DataItemDef("search.json.mozlz4",         "Search Engines",           "search_engines",   False),
    DataItemDef("search-metadata.json",       "Search Metadata",          "search_engines",   False),
    DataItemDef("containers.json",            "Container Tabs Config",    "settings",         False),
    DataItemDef("xulstore.json",              "XUL Store (UI layout)",    "settings",         False),
    DataItemDef("chrome/userChrome.css",      "User Chrome CSS",          "settings",         False),
    DataItemDef("chrome/userContent.css",     "User Content CSS",         "settings",         False),
    DataItemDef("mimeTypes.rdf",              "MIME Types",               "settings",         False),
    DataItemDef("mimeTypes.json",             "MIME Types JSON",          "settings",         False),
    DataItemDef("SiteSecurityServiceState.bin","HSTS State",              "certificates",     False, sensitive=True),
    # Autofill
    DataItemDef("formhistory.sqlite",         "Autofill History DB",      "autofill",         True),
    DataItemDef("autofill-profiles.json",     "Autofill Profiles JSON",   "autofill",         False),
    # Certificates / Security
    DataItemDef("cert9.db",                   "Certificates DB (cert9)",  "certificates",     True,  sensitive=True),
    DataItemDef("cert8.db",                   "Certificates DB (cert8)",  "certificates",     True,  sensitive=True),
    DataItemDef("pkcs11.txt",                 "PKCS11 Module Config",     "certificates",     False, sensitive=True),
    DataItemDef("secmod.db",                  "Security Module DB",       "certificates",     True,  sensitive=True),
    # Downloads
    DataItemDef("downloads.sqlite",           "Downloads DB (legacy)",    "downloads",        True),
    # Storage / Web apps
    DataItemDef("webappsstore.sqlite",        "Web App Storage DB",       "storage",          True),
    DataItemDef("content-prefs.sqlite",       "Per-site Preferences DB",  "content_settings", True),
    # Extensions
    DataItemDef("addonStartup.json.lz4",      "Addon Startup Cache",      "extensions",       False),
    DataItemDef("addons.json",                "Addons Metadata",          "extensions",       False),
    DataItemDef("extensions.json",            "Extensions Metadata",      "extensions",       False),
    DataItemDef("extension-preferences.json", "Extension Preferences",    "extensions",       False),
    DataItemDef("extension-settings.json",    "Extension Settings",       "extensions",       False),
    DataItemDef("browser-extension-data",     "Extension Data dir",       "extensions",       False, True),
    # Sync
    DataItemDef("synced-tabs.db",             "Synced Tabs DB",           "sync_state",       True,  sensitive=True),
    # Notifications
    DataItemDef("notificationstore.json",     "Notification Store",       "notifications",    False),
    # Spell check
    DataItemDef("persdict.dat",               "Personal Dictionary",      "spell_check",      False),
    # Crash reports
    DataItemDef("minidumps",                  "Crash Minidumps dir",      "crash_reports",    False, True),
    # Telemetry state (useful for full restore)
    DataItemDef("times.json",                 "Startup Times",            "settings",         False),
    DataItemDef("compatibility.ini",          "Compatibility Config",     "settings",         False),
]

FIREFOX_DIRS: list[DataItemDef] = [
    DataItemDef("extensions",             "Extensions Directory",      "extensions",       False, True),
    DataItemDef("extension-data",         "Extension Data",            "extensions",       False, True),
    DataItemDef("storage",                "Storage (IndexedDB/etc)",   "storage",          False, True),
    DataItemDef("storage/default",        "Storage Default",           "storage",          False, True),
    DataItemDef("datareporting",          "Telemetry / Reporting",     "settings",         False, True),
    DataItemDef("crashes",                "Crash Reports",             "crash_reports",    False, True),
    DataItemDef("weave",                  "Firefox Sync Data",         "sync_state",       False, True, sensitive=True),
    DataItemDef("saved-telemetry-pings",  "Telemetry Pings",           "settings",         False, True),
    DataItemDef("thumbnails",             "Page Thumbnails",           "history",          False, True),
    DataItemDef("startupCache",           "Startup Cache",             "storage",          False, True),
    DataItemDef("safebrowsing",           "Safe Browsing Cache",       "certificates",     False, True),
    DataItemDef("security_state",         "Security State",            "certificates",     False, True, sensitive=True),
    DataItemDef("chrome",                 "Chrome CSS overrides",      "settings",         False, True),
    DataItemDef("bookmarkbackups",        "Bookmark Backups",          "bookmarks",        False, True),
    DataItemDef("gmp",                    "GMP Plugins",               "media_licenses",   False, True),
    DataItemDef("gmp-gmpopenh264",        "OpenH264 Plugin",           "media_licenses",   False, True),
    DataItemDef("gmp-widevinecdm",        "Widevine CDM",              "media_licenses",   False, True),
    DataItemDef("sessionstore-backups",   "Session Backups",           "pinned_tabs",      False, True),
    DataItemDef("shader-cache",           "Shader Cache",              "storage",          False, True),
    DataItemDef("profile-images",         "Profile Images",            "profile_picture",  False, True),
]


class FirefoxAdapter(BrowserAdapter):
    """Base adapter for all Firefox-based browsers."""
    is_firefox_like = True
    profile_dirs    = []          # discovered dynamically via profiles.ini
    fs_markers      = FIREFOX_FS_MARKERS
    data_files      = FIREFOX_FILES
    data_dirs       = FIREFOX_DIRS
