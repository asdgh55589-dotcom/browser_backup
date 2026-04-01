"""test_integrity.py — SQLite integrity helpers."""
import sqlite3, pytest
from pathlib import Path
from core.integrity import check_sqlite, check_sqlite_wal, sha256, write_checksum_file, verify_checksum_file


def make_sqlite(path: Path) -> Path:
    conn = sqlite3.connect(str(path))
    conn.execute("CREATE TABLE t (id INTEGER PRIMARY KEY, v TEXT)")
    conn.execute("INSERT INTO t VALUES (1,'hello')")
    conn.commit(); conn.close()
    return path


def test_check_sqlite_ok(tmp_path):
    db = make_sqlite(tmp_path / "test.db")
    ok, msg = check_sqlite(db)
    assert ok, msg


def test_check_sqlite_missing(tmp_path):
    ok, msg = check_sqlite(tmp_path / "nonexistent.db")
    assert not ok
    assert "not found" in msg


def test_check_sqlite_empty(tmp_path):
    empty = tmp_path / "empty.db"
    empty.write_bytes(b"")
    ok, msg = check_sqlite(empty)
    assert not ok


def test_wal_detection(tmp_path):
    db = tmp_path / "db.sqlite"
    db.write_bytes(b"x")
    assert not check_sqlite_wal(db)
    wal = Path(str(db) + "-wal")
    wal.write_bytes(b"x")
    assert check_sqlite_wal(db)


def test_checksum_roundtrip(tmp_path):
    f = tmp_path / "archive.tar.gz"
    f.write_bytes(b"test data " * 1000)
    cs = write_checksum_file(f)
    assert cs and cs.exists()
    ok, msg = verify_checksum_file(f)
    assert ok, msg


def test_checksum_tampered(tmp_path):
    f = tmp_path / "archive.tar.gz"
    f.write_bytes(b"original data")
    write_checksum_file(f)
    f.write_bytes(b"tampered data")
    ok, msg = verify_checksum_file(f)
    assert not ok
    assert "MISMATCH" in msg
