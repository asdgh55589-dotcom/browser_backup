"""
catalog.py — SQLite catalog that records every backup/restore operation.
"""
from __future__ import annotations

import json
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Optional

from config import CATALOG_FILENAME
from logger import get_logger

log = get_logger()

_CATALOG_DIR  = Path.home() / ".config" / "browser_backup"
_CATALOG_PATH = _CATALOG_DIR / CATALOG_FILENAME

_SCHEMA = """
CREATE TABLE IF NOT EXISTS backups (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at   TEXT    NOT NULL,
    archive      TEXT    NOT NULL,
    archive_size INTEGER DEFAULT 0,
    encrypted    INTEGER DEFAULT 0,
    incremental  INTEGER DEFAULT 0,
    browsers     TEXT    DEFAULT '[]',
    categories   TEXT    DEFAULT '[]',
    checksum     TEXT    DEFAULT '',
    backend      TEXT    DEFAULT 'local',
    errors       INTEGER DEFAULT 0,
    sqlite_warns INTEGER DEFAULT 0,
    notes        TEXT    DEFAULT ''
);
CREATE TABLE IF NOT EXISTS restores (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    restored_at  TEXT    NOT NULL,
    archive      TEXT    NOT NULL,
    categories   TEXT    DEFAULT '[]',
    errors       INTEGER DEFAULT 0,
    notes        TEXT    DEFAULT ''
);
"""


class Catalog:
    def __init__(self, path: Path = _CATALOG_PATH) -> None:
        self.path = path
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(str(self.path), check_same_thread=False)
        self._conn.executescript(_SCHEMA)
        self._conn.commit()

    def record_backup(self, archive: Path, browsers: list[str],
                      categories: list[str], encrypted: bool = False,
                      incremental: bool = False, errors: int = 0,
                      sqlite_warns: int = 0, checksum: str = "",
                      backend: str = "local", notes: str = "") -> int:
        size = archive.stat().st_size if archive.exists() else 0
        cur = self._conn.execute(
            """INSERT INTO backups
               (created_at,archive,archive_size,encrypted,incremental,
                browsers,categories,checksum,backend,errors,sqlite_warns,notes)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
            (datetime.now().isoformat(timespec="seconds"), str(archive), size,
             int(encrypted), int(incremental), json.dumps(browsers),
             json.dumps(categories), checksum, backend, errors, sqlite_warns, notes),
        )
        self._conn.commit()
        return cur.lastrowid

    def record_restore(self, archive: Path, categories: list[str],
                       errors: int = 0, notes: str = "") -> int:
        cur = self._conn.execute(
            "INSERT INTO restores (restored_at,archive,categories,errors,notes) VALUES (?,?,?,?,?)",
            (datetime.now().isoformat(timespec="seconds"), str(archive),
             json.dumps(categories), errors, notes),
        )
        self._conn.commit()
        return cur.lastrowid

    def list_backups(self, limit: int = 50) -> list[dict]:
        rows = self._conn.execute(
            "SELECT * FROM backups ORDER BY created_at DESC LIMIT ?", (limit,)
        ).fetchall()
        cols = [d[0] for d in self._conn.execute("PRAGMA table_info(backups)").fetchall()]
        return [dict(zip(cols, row)) for row in rows]

    def latest_backup(self) -> Optional[dict]:
        rows = self.list_backups(limit=1)
        return rows[0] if rows else None

    def close(self) -> None:
        self._conn.close()
