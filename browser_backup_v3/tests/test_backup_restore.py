"""test_backup_restore.py — Backup/restore integration."""
import json, tarfile, pytest
from pathlib import Path


def test_backup_creates_archive(tmp_home, monkeypatch, tmp_path):
    monkeypatch.setattr("core.scanner.HOME", tmp_home)
    monkeypatch.setattr("core.backup.HOME", tmp_home)
    from browsers import get_adapter
    from browsers.base import DiscoveredRoot
    from core.scanner import scan_browser
    from core.backup import run_backup
    from config import INSTALL_STANDARD

    adapter = get_adapter("chrome")
    root = DiscoveredRoot(
        path=tmp_home / ".config" / "google-chrome",
        install_type=INSTALL_STANDARD,
        rel_to_home=Path(".config/google-chrome"),
        browser_key="chrome",
    )
    items = [i for i in scan_browser(adapter, [root]) if i.found]
    archive = run_backup(items, tmp_path / "out")
    assert archive is not None and archive.exists()
    assert tarfile.is_tarfile(archive)
    with tarfile.open(archive) as tar:
        names = tar.getnames()
    assert any("manifest.json" in n for n in names)


def test_restore_from_archive(fake_archive, tmp_home, monkeypatch, tmp_path):
    monkeypatch.setattr("core.restore.HOME", tmp_home)
    from core.restore import run_restore
    ok = run_restore(fake_archive, dry_run=True)
    assert ok


def test_dry_run_no_writes(tmp_home, monkeypatch, tmp_path):
    monkeypatch.setattr("core.scanner.HOME", tmp_home)
    monkeypatch.setattr("core.backup.HOME", tmp_home)
    from browsers import get_adapter
    from browsers.base import DiscoveredRoot
    from core.scanner import scan_browser
    from core.backup import run_backup
    from config import INSTALL_STANDARD

    adapter = get_adapter("chrome")
    root = DiscoveredRoot(
        path=tmp_home / ".config" / "google-chrome",
        install_type=INSTALL_STANDARD,
        rel_to_home=Path(".config/google-chrome"),
        browser_key="chrome",
    )
    items = [i for i in scan_browser(adapter, [root]) if i.found]
    out_dir = tmp_path / "out_dry"
    result = run_backup(items, out_dir, dry_run=True)
    assert result is None
    assert not out_dir.exists()
