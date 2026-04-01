"""conftest.py — pytest fixtures for browser_backup v3 tests."""
import json, tarfile, tempfile
import pytest
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


@pytest.fixture
def tmp_home(tmp_path):
    """A temporary HOME directory with fake browser data."""
    home = tmp_path / "home" / "testuser"
    # Fake Chrome profile
    chrome = home / ".config" / "google-chrome" / "Default"
    chrome.mkdir(parents=True)
    (chrome / "Bookmarks").write_text('{"roots":{"bookmark_bar":{"children":[]}}}')
    (chrome / "Preferences").write_text('{"profile":{"name":"Person 1"}}')
    # Create a minimal valid SQLite file (History)
    import sqlite3
    hist = chrome / "History"
    conn = sqlite3.connect(str(hist))
    conn.execute("CREATE TABLE IF NOT EXISTS urls (id INTEGER PRIMARY KEY, url TEXT)")
    conn.execute("INSERT INTO urls VALUES (1, 'https://example.com')")
    conn.commit(); conn.close()
    return home


@pytest.fixture
def fake_chrome_root(tmp_home):
    return tmp_home / ".config" / "google-chrome"


@pytest.fixture
def fake_archive(tmp_path, tmp_home):
    """A valid .tar.gz backup archive for restore tests."""
    import sys; sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    archive = tmp_path / "browser_backup_test.tar.gz"
    with tarfile.open(archive, "w:gz") as tar:
        manifest = {
            "tool_version": "3.0.0",
            "created_at": "2025-01-01T12:00:00",
            "hostname": "testhost",
            "username": "testuser",
            "home_dir": str(tmp_home),
            "os_release": "Ubuntu 24.04",
            "encrypted": False,
            "items": [
                {
                    "browser": "chrome",
                    "install_type": "standard",
                    "profile": "Default",
                    "data_type": "Bookmarks",
                    "category": "bookmarks",
                    "path": str(tmp_home / ".config/google-chrome/Default/Bookmarks"),
                    "rel_to_home": ".config/google-chrome/Default/Bookmarks",
                    "is_sqlite": False,
                    "is_dir": False,
                    "sensitive": False,
                }
            ],
        }
        with tempfile.TemporaryDirectory() as staging:
            stage = Path(staging)
            dest = stage / ".config/google-chrome/Default"
            dest.mkdir(parents=True)
            (dest / "Bookmarks").write_text('{"roots":{}}')
            mf = stage / "manifest.json"
            mf.write_text(json.dumps(manifest))
            tar.add(str(stage), arcname="browser_backup")
    return archive
