"""test_scanner.py — DataItem scanning."""
import pytest
from pathlib import Path
from browsers.base import DiscoveredRoot
from config import INSTALL_STANDARD


def test_chromium_scan_finds_bookmarks(tmp_home, monkeypatch):
    monkeypatch.setattr("core.scanner.HOME", tmp_home)
    from browsers import get_adapter
    from core.scanner import scan_browser
    adapter = get_adapter("chrome")
    root = DiscoveredRoot(
        path=tmp_home / ".config" / "google-chrome",
        install_type=INSTALL_STANDARD,
        rel_to_home=Path(".config/google-chrome"),
        browser_key="chrome",
    )
    items = scan_browser(adapter, [root])
    found = [i for i in items if i.found]
    categories = {i.category for i in found}
    assert "bookmarks" in categories
    assert "settings" in categories


def test_group_by_category(tmp_home, monkeypatch):
    monkeypatch.setattr("core.scanner.HOME", tmp_home)
    from browsers import get_adapter
    from browsers.base import DiscoveredRoot
    from core.scanner import scan_browser, group_by_category
    adapter = get_adapter("chrome")
    root = DiscoveredRoot(
        path=tmp_home / ".config" / "google-chrome",
        install_type=INSTALL_STANDARD,
        rel_to_home=Path(".config/google-chrome"),
        browser_key="chrome",
    )
    items = scan_browser(adapter, [root])
    grouped = group_by_category(items)
    assert isinstance(grouped, dict)
    assert all(len(v) > 0 for v in grouped.values())
