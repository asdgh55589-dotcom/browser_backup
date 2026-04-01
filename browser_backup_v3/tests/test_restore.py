"""tests/test_restore.py — Restore engine tests."""
import sys; sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent.parent))
import json, pytest
from pathlib import Path
from browsers import get_adapter
from browsers.base import DiscoveredRoot
from core.scanner import scan_browser
from core.backup import run_backup
from core.restore import run_restore
from logger import setup_logging

setup_logging(log_file=Path("/tmp/test_restore.log"))


def _backup(root_path, adapter_key, output_dir, monkeypatch):
    import core.scanner, core.backup
    home = root_path.parent.parent
    monkeypatch.setattr(core.scanner, "HOME", home)
    monkeypatch.setattr(core.backup,  "HOME", home)
    adapter = get_adapter(adapter_key)
    root = DiscoveredRoot(root_path, "standard", root_path.relative_to(home), adapter_key)
    items = [i for i in scan_browser(adapter, [root]) if i.found]
    return run_backup(items, output_dir)


def test_restore_roundtrip(fake_chrome_root, tmp_output, tmp_path, monkeypatch):
    import core.restore
    archive = _backup(fake_chrome_root, "chrome", tmp_output, monkeypatch)
    assert archive is not None

    # Restore to a different temp HOME
    restore_home = tmp_path / "restore_home"
    restore_home.mkdir()
    monkeypatch.setattr(core.restore, "HOME", restore_home)

    ok = run_restore(archive)
    assert ok
    # Check bookmarks was restored
    restored_bookmarks = restore_home / ".config" / "google-chrome" / "Default" / "Bookmarks"
    assert restored_bookmarks.exists()


def test_restore_dry_run(fake_chrome_root, tmp_output, tmp_path, monkeypatch):
    import core.restore
    archive = _backup(fake_chrome_root, "chrome", tmp_output, monkeypatch)
    restore_home = tmp_path / "restore_home2"
    restore_home.mkdir()
    monkeypatch.setattr(core.restore, "HOME", restore_home)
    ok = run_restore(archive, dry_run=True)
    assert ok
    # Nothing written
    assert not (restore_home / ".config").exists()


def test_restore_category_filter(fake_chrome_root, tmp_output, tmp_path, monkeypatch):
    import core.restore
    archive = _backup(fake_chrome_root, "chrome", tmp_output, monkeypatch)
    restore_home = tmp_path / "restore_home3"
    restore_home.mkdir()
    monkeypatch.setattr(core.restore, "HOME", restore_home)
    ok = run_restore(archive, categories=["bookmarks"])
    assert ok
    # Bookmarks should exist
    assert (restore_home / ".config" / "google-chrome" / "Default" / "Bookmarks").exists()
