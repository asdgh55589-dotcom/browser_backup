"""tests/test_backup.py — Backup engine tests."""
import sys; sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent.parent))
import tarfile, pytest
from pathlib import Path
from browsers import get_adapter
from browsers.base import DiscoveredRoot
from core.scanner import scan_browser
from core.backup import run_backup
from logger import setup_logging
from pathlib import Path

setup_logging(log_file=Path("/tmp/test_backup.log"))


def _get_found_items(root_path, adapter_key, monkeypatch):
    import core.scanner
    monkeypatch.setattr(core.scanner, "HOME", root_path.parent.parent)
    adapter = get_adapter(adapter_key)
    root = DiscoveredRoot(root_path, "standard",
                          root_path.relative_to(root_path.parent.parent), adapter_key)
    items = scan_browser(adapter, [root])
    return [i for i in items if i.found]


def test_backup_creates_archive(fake_chrome_root, tmp_output, monkeypatch):
    import core.backup
    monkeypatch.setattr(core.backup, "HOME", fake_chrome_root.parent.parent)
    found = _get_found_items(fake_chrome_root, "chrome", monkeypatch)
    archive = run_backup(found, tmp_output)
    assert archive is not None
    assert archive.exists()
    assert archive.suffix in (".gz",)
    sha = archive.with_suffix(archive.suffix + ".sha256")
    assert sha.exists()


def test_backup_archive_contains_manifest(fake_chrome_root, tmp_output, monkeypatch):
    import core.backup
    monkeypatch.setattr(core.backup, "HOME", fake_chrome_root.parent.parent)
    found = _get_found_items(fake_chrome_root, "chrome", monkeypatch)
    archive = run_backup(found, tmp_output)
    with tarfile.open(archive, "r:gz") as tar:
        names = tar.getnames()
    assert any("manifest.json" in n for n in names)


def test_backup_dry_run_no_files(fake_chrome_root, tmp_output, monkeypatch):
    import core.backup
    monkeypatch.setattr(core.backup, "HOME", fake_chrome_root.parent.parent)
    found = _get_found_items(fake_chrome_root, "chrome", monkeypatch)
    result = run_backup(found, tmp_output, dry_run=True)
    assert result is None
    assert list(tmp_output.iterdir()) == []


def test_backup_firefox(fake_firefox_root, tmp_output, monkeypatch):
    import core.backup, core.scanner
    monkeypatch.setattr(core.backup,   "HOME", fake_firefox_root.parent.parent)
    monkeypatch.setattr(core.scanner,  "HOME", fake_firefox_root.parent.parent)
    found = _get_found_items(fake_firefox_root, "firefox", monkeypatch)
    archive = run_backup(found, tmp_output)
    assert archive is not None
