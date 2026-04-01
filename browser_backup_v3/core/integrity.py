"""
core/integrity.py — File integrity helpers.

  • SQLite PRAGMA integrity_check + foreign_key_check + WAL checkpoint
  • tar.gz archive member count verification
  • SHA-256 checksum file write / verify
  • Atomic SQLite copy (checkpoint WAL before copying)
"""
from __future__ import annotations

import hashlib
import shutil
import sqlite3
import tarfile
import tempfile
from pathlib import Path
from typing import Optional, Tuple

from logger import get_logger

log = get_logger()


# ─────────────────────────────────────────────────────────────────────────────
# SQLite helpers
# ─────────────────────────────────────────────────────────────────────────────

def check_sqlite(path: Path) -> Tuple[bool, str]:
    """
    Run PRAGMA integrity_check + foreign_key_check on *path* (read-only).
    Returns (ok, message).
    """
    if not path.exists():
        return False, "file not found"
    if path.stat().st_size == 0:
        return False, "empty file"
    try:
        uri = f"file:{path}?mode=ro"
        with sqlite3.connect(uri, uri=True, timeout=10) as conn:
            conn.execute("PRAGMA journal_mode=OFF;")
            rows = conn.execute("PRAGMA integrity_check(20);").fetchall()
            results = [r[0] for r in rows]
            if results != ["ok"]:
                return False, "integrity_check: " + "; ".join(results[:5])
            try:
                fk = conn.execute("PRAGMA foreign_key_check;").fetchall()
                if fk:
                    return False, f"foreign_key_check: {len(fk)} violation(s)"
            except sqlite3.OperationalError:
                pass
        return True, "ok"
    except sqlite3.DatabaseError as exc:
        return False, f"DatabaseError: {exc}"
    except Exception as exc:
        return False, f"error: {exc}"


def checkpoint_wal(path: Path) -> bool:
    """
    Force a WAL checkpoint on *path* to flush pending writes.
    Returns True on success.  Safe to call on non-WAL databases.
    """
    try:
        with sqlite3.connect(str(path), timeout=15) as conn:
            conn.execute("PRAGMA wal_checkpoint(TRUNCATE);")
        return True
    except Exception as exc:
        log.debug("WAL checkpoint failed for %s: %s", path.name, exc)
        return False


def check_sqlite_wal(path: Path) -> bool:
    """Return True if WAL or SHM side-files exist (database may be live)."""
    return (
        Path(str(path) + "-wal").exists() or
        Path(str(path) + "-shm").exists()
    )


def safe_sqlite_copy(src: Path, dst: Path) -> Tuple[bool, str]:
    """
    Copy a SQLite database safely:
      1. Checkpoint WAL on source (best-effort).
      2. Copy src → dst.
      3. Also copy -wal and -shm if they exist (for live databases).
      4. Run integrity_check on the copy.
    Returns (ok, message).
    """
    # Step 1: checkpoint
    if check_sqlite_wal(src):
        log.debug("WAL present for %s — attempting checkpoint", src.name)
        checkpoint_wal(src)

    # Step 2: copy main file
    try:
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(str(src), str(dst))
    except OSError as exc:
        return False, f"copy failed: {exc}"

    # Step 3: copy WAL/SHM side-files if present (for in-progress checkpoints)
    for suffix in ("-wal", "-shm"):
        side = Path(str(src) + suffix)
        if side.exists():
            try:
                shutil.copy2(str(side), str(dst) + suffix)
            except OSError:
                pass

    # Step 4: verify
    ok, msg = check_sqlite(dst)
    return ok, msg


# ─────────────────────────────────────────────────────────────────────────────
# Archive verification
# ─────────────────────────────────────────────────────────────────────────────

def verify_archive(
    path: Path,
    password:   Optional[str] = None,
    decrypt_fn  = None,
) -> Tuple[bool, int]:
    """Verify archive integrity. Returns (ok, member_count)."""
    log.info("Verifying archive: %s", path.name)
    work_path = path

    with tempfile.TemporaryDirectory(prefix="bbv_") as tmpdir:
        if path.suffix == ".enc" or path.name.endswith(".enc"):
            if not (password and decrypt_fn):
                log.error("Cannot verify encrypted archive without password.")
                return False, 0
            tmp_tar = Path(tmpdir) / "check.tar.gz"
            try:
                decrypt_fn(path, tmp_tar, password)
                work_path = tmp_tar
            except Exception as exc:
                log.error("Decryption failed during verification: %s", exc)
                return False, 0

        try:
            with tarfile.open(work_path, "r:gz") as tar:
                members = tar.getmembers()
            count = len(members)
            log.info("Archive verified ✔  (%d member(s))", count)
            return True, count
        except tarfile.TarError as exc:
            log.error("Archive corrupt: %s", exc)
            return False, 0
        except Exception as exc:
            log.error("Verification error: %s", exc)
            return False, 0


# ─────────────────────────────────────────────────────────────────────────────
# SHA-256 helpers
# ─────────────────────────────────────────────────────────────────────────────

def sha256(path: Path, chunk: int = 1 << 20) -> str:
    h = hashlib.sha256()
    try:
        with open(path, "rb") as f:
            for blk in iter(lambda: f.read(chunk), b""):
                h.update(blk)
        return h.hexdigest()
    except OSError as exc:
        log.warning("Cannot hash %s: %s", path, exc)
        return ""


def write_checksum_file(archive_path: Path) -> Optional[Path]:
    digest = sha256(archive_path)
    if not digest:
        return None
    cs_path = archive_path.with_suffix(archive_path.suffix + ".sha256")
    try:
        cs_path.write_text(f"{digest}  {archive_path.name}\n", encoding="utf-8")
        log.info("Checksum written: %s", cs_path.name)
        return cs_path
    except OSError as exc:
        log.warning("Could not write checksum: %s", exc)
        return None


def verify_checksum_file(archive_path: Path) -> Tuple[bool, str]:
    cs_path = archive_path.with_suffix(archive_path.suffix + ".sha256")
    if not cs_path.exists():
        return False, "no checksum file"
    try:
        expected = cs_path.read_text(encoding="utf-8").strip().split()[0]
    except (OSError, IndexError) as exc:
        return False, f"cannot read checksum: {exc}"
    actual = sha256(archive_path)
    if not actual:
        return False, "cannot compute hash"
    if actual == expected:
        return True, "✔ checksum match"
    return False, f"MISMATCH — expected {expected[:12]}… got {actual[:12]}…"
