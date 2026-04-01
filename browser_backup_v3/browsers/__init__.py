"""
browsers/__init__.py — Registers all browser adapters and exposes
BROWSER_REGISTRY: dict[key, BrowserAdapter subclass].
"""
from __future__ import annotations

from browsers.chromium_base import ChromiumAdapter
from browsers.firefox_base  import FirefoxAdapter
import config


# ─────────────────────────────────────────────────────────────────────────────
# Chromium family
# ─────────────────────────────────────────────────────────────────────────────

class ChromeAdapter(ChromiumAdapter):
    key          = "chrome"
    display_name = "Google Chrome"
    emoji        = "🌐"
    process_names = ["chrome", "google-chrome", "google-chrome-stable",
                     "google-chrome-beta", "google-chrome-unstable"]
    standard_paths = [
        ".config/google-chrome",
        ".config/google-chrome-beta",
        ".config/google-chrome-unstable",
    ]
    snap_paths    = ["snap/google-chrome/current/.config/google-chrome",
                     "snap/google-chrome/common/.config/google-chrome"]
    flatpak_paths = [".var/app/com.google.Chrome/config/google-chrome",
                     ".var/app/com.google.ChromeDev/config/google-chrome",
                     ".var/app/com.google.ChromeCanary/config/google-chrome"]
    legacy_paths  = [".google-chrome"]
    snap_hints    = ["google-chrome", "chrome"]
    flatpak_hints = ["com.google.chrome", "com.google.chromedev"]
    fs_markers    = ["Default/Preferences", "Default/History", "Local State",
                     "Default/Bookmarks"]


class EdgeAdapter(ChromiumAdapter):
    key          = "edge"
    display_name = "Microsoft Edge"
    emoji        = "🌊"
    process_names = ["msedge", "microsoft-edge", "microsoft-edge-stable",
                     "microsoft-edge-beta", "microsoft-edge-dev"]
    standard_paths = [
        ".config/microsoft-edge",
        ".config/microsoft-edge-beta",
        ".config/microsoft-edge-dev",
        ".config/microsoft-edge-canary",
    ]
    snap_paths    = ["snap/microsoft-edge/current/.config/microsoft-edge",
                     "snap/microsoft-edge-stable/current/.config/microsoft-edge"]
    flatpak_paths = [".var/app/com.microsoft.Edge/config/microsoft-edge",
                     ".var/app/com.microsoft.Edge/config/microsoft-edge-beta"]
    snap_hints    = ["microsoft-edge", "edge"]
    flatpak_hints = ["com.microsoft.edge"]
    fs_markers    = ["Default/Preferences", "Default/History", "Local State"]


class BraveAdapter(ChromiumAdapter):
    key          = "brave"
    display_name = "Brave Browser"
    emoji        = "🦁"
    process_names = ["brave", "brave-browser", "brave-browser-stable",
                     "brave-browser-beta", "brave-browser-nightly"]
    standard_paths = [
        ".config/BraveSoftware/Brave-Browser",
        ".config/BraveSoftware/Brave-Browser-Beta",
        ".config/BraveSoftware/Brave-Browser-Nightly",
    ]
    snap_paths    = ["snap/brave/current/.config/BraveSoftware/Brave-Browser",
                     "snap/brave/common/.config/BraveSoftware/Brave-Browser"]
    flatpak_paths = [".var/app/com.brave.Browser/config/BraveSoftware/Brave-Browser"]
    snap_hints    = ["brave", "brave-browser"]
    flatpak_hints = ["com.brave.browser"]
    fs_markers    = ["Default/Preferences", "Default/History", "Local State"]


class OperaAdapter(ChromiumAdapter):
    key          = "opera"
    display_name = "Opera"
    emoji        = "🔴"
    process_names = ["opera", "opera-stable", "opera-beta", "opera-developer"]
    standard_paths = [
        ".config/opera",
        ".config/opera-beta",
        ".config/opera-developer",
    ]
    snap_paths    = ["snap/opera/current/.config/opera",
                     "snap/opera/common/.config/opera"]
    flatpak_paths = [".var/app/com.opera.Opera/config/opera"]
    snap_hints    = ["opera"]
    flatpak_hints = ["com.opera.opera"]
    fs_markers    = ["Default/Preferences", "Default/History", "Local State"]


class OperaGXAdapter(ChromiumAdapter):
    key          = "operagx"
    display_name = "Opera GX"
    emoji        = "🎮"
    process_names = ["opera-gx", "opera_gx_stable"]
    standard_paths = [".config/opera-gx-stable"]
    snap_paths    = ["snap/opera-gx/current/.config/opera-gx"]
    flatpak_paths = []
    snap_hints    = ["opera-gx"]
    flatpak_hints = []
    fs_markers    = ["Default/Preferences", "Default/History", "Local State"]


class VivaldiAdapter(ChromiumAdapter):
    key          = "vivaldi"
    display_name = "Vivaldi"
    emoji        = "🦋"
    process_names = ["vivaldi", "vivaldi-stable", "vivaldi-snapshot"]
    standard_paths = [
        ".config/vivaldi",
        ".config/vivaldi-snapshot",
    ]
    snap_paths    = ["snap/vivaldi/current/.config/vivaldi",
                     "snap/vivaldi/common/.config/vivaldi"]
    flatpak_paths = [".var/app/com.vivaldi.Vivaldi/config/vivaldi"]
    snap_hints    = ["vivaldi"]
    flatpak_hints = ["com.vivaldi.vivaldi"]
    fs_markers    = ["Default/Preferences", "Default/History", "Local State"]


class ChromiumAdapter2(ChromiumAdapter):
    """Open-source Chromium browser."""
    key          = "chromium"
    display_name = "Chromium"
    emoji        = "🔵"
    process_names = ["chromium", "chromium-browser", "chromium-freeworld"]
    standard_paths = [".config/chromium"]
    snap_paths    = ["snap/chromium/current/.config/chromium",
                     "snap/chromium-browser/current/.config/chromium",
                     "snap/chromium/common/.config/chromium"]
    flatpak_paths = [".var/app/org.chromium.Chromium/config/chromium"]
    legacy_paths  = [".chromium"]
    snap_hints    = ["chromium", "chromium-browser"]
    flatpak_hints = ["org.chromium.chromium"]
    fs_markers    = ["Default/Preferences", "Default/History", "Local State"]


# ─────────────────────────────────────────────────────────────────────────────
# Firefox family
# ─────────────────────────────────────────────────────────────────────────────

class FirefoxBrowserAdapter(FirefoxAdapter):
    key          = "firefox"
    display_name = "Mozilla Firefox"
    emoji        = "🦊"
    process_names = ["firefox", "firefox-bin", "firefox-esr",
                     "firefox-stable", "firefox-developer-edition"]
    standard_paths = [".mozilla/firefox"]
    snap_paths    = ["snap/firefox/current/.mozilla/firefox",
                     "snap/firefox/common/.mozilla/firefox"]
    flatpak_paths = [".var/app/org.mozilla.firefox/data/.mozilla/firefox",
                     ".var/app/org.mozilla.Firefox/data/.mozilla/firefox"]
    legacy_paths  = [".firefox"]
    snap_hints    = ["firefox", "firefox-esr"]
    flatpak_hints = ["org.mozilla.firefox"]
    fs_markers    = ["profiles.ini", "installs.ini"]


class LibreWolfAdapter(FirefoxAdapter):
    key          = "librewolf"
    display_name = "LibreWolf"
    emoji        = "🐺"
    process_names = ["librewolf", "librewolf-bin"]
    standard_paths = [
        ".librewolf",
        ".mozilla/librewolf",
        ".config/librewolf",
    ]
    snap_paths    = ["snap/librewolf/current/.librewolf"]
    flatpak_paths = [".var/app/io.gitlab.librewolf-community/data/.librewolf"]
    snap_hints    = ["librewolf"]
    flatpak_hints = ["io.gitlab.librewolf-community"]
    fs_markers    = ["profiles.ini", "installs.ini"]


class WaterfoxAdapter(FirefoxAdapter):
    key          = "waterfox"
    display_name = "Waterfox"
    emoji        = "🌊"
    process_names = ["waterfox", "waterfox-bin", "waterfox-current",
                     "waterfox-classic"]
    standard_paths = [
        ".waterfox",
        ".mozilla/waterfox",
        ".config/waterfox",
    ]
    snap_paths    = ["snap/waterfox/current/.waterfox"]
    flatpak_paths = [".var/app/net.waterfox.waterfox/data/.waterfox"]
    snap_hints    = ["waterfox"]
    flatpak_hints = ["net.waterfox.waterfox"]
    fs_markers    = ["profiles.ini", "installs.ini"]


class TorBrowserAdapter(FirefoxAdapter):
    key          = "torbrowser"
    display_name = "Tor Browser"
    emoji        = "🧅"
    process_names = ["firefox", "tor-browser", "torbrowser", "start-tor-browser"]
    standard_paths = [
        ".local/share/torbrowser/tbb/x86_64/tor-browser/Browser/TorBrowser/Data/Browser",
        ".local/share/torbrowser/tbb/i686/tor-browser/Browser/TorBrowser/Data/Browser",
        "torbrowser/tor-browser/Browser/TorBrowser/Data/Browser",
        ".tor-browser",
    ]
    snap_paths    = ["snap/torbrowser-launcher/current/.local/share/torbrowser"]
    flatpak_paths = [".var/app/com.github.micahflee.torbrowser-launcher/data"]
    snap_hints    = ["torbrowser", "tor-browser"]
    flatpak_hints = ["com.github.micahflee.torbrowser-launcher"]
    appimage_paths = [
        "torbrowser_launcher",
        ".local/bin/torbrowser",
    ]
    fs_markers    = ["profiles.ini", "installs.ini"]


class FloorpAdapter(FirefoxAdapter):
    key          = "floorp"
    display_name = "Floorp"
    emoji        = "🦈"
    process_names = ["floorp", "floorp-bin"]
    standard_paths = [
        ".floorp",
        ".mozilla/floorp",
        ".config/floorp",
    ]
    snap_paths    = ["snap/floorp/current/.floorp"]
    flatpak_paths = [".var/app/one.ablaze.floorp/data/.floorp"]
    snap_hints    = ["floorp"]
    flatpak_hints = ["one.ablaze.floorp"]
    fs_markers    = ["profiles.ini", "installs.ini"]


# ─────────────────────────────────────────────────────────────────────────────
# Register all adapters
# ─────────────────────────────────────────────────────────────────────────────

_ALL_ADAPTERS: list[type] = [
    # Chromium family
    ChromeAdapter, ChromiumAdapter2, EdgeAdapter, BraveAdapter,
    OperaAdapter, OperaGXAdapter, VivaldiAdapter,
    # Firefox family
    FirefoxBrowserAdapter, LibreWolfAdapter, WaterfoxAdapter,
    TorBrowserAdapter, FloorpAdapter,
]

for _cls in _ALL_ADAPTERS:
    config.BROWSER_REGISTRY[_cls.key] = _cls


def get_adapter(key: str) -> type | None:
    """Return the adapter class for a browser key, or None."""
    return config.BROWSER_REGISTRY.get(key)


def all_adapters() -> list[type]:
    """Return list of all registered adapter classes."""
    return list(config.BROWSER_REGISTRY.values())
