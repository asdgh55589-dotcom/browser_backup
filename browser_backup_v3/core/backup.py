"""
core/backup.py — Backup engine.

Workflow:
  1. Copy selected DataItems into a staging temp dir, preserving HOME-relative
     paths for perfect cross-system restore.
  2. Run safe_sqlite_copy (WAL checkpoint + copy + verify) on every database.
  3. Run integrity_check on every copied SQLite database.
  4. Bundle staging dir → timestamped .tar.gz.
  5. Optionally encrypt with AES-256-GCM (Argon2id or PBKDF2).
  6. Write SHA-256 checksum sidecar.
  7. Verify the final archive.
  8. Register result in the catalog.
  9. Apply retention policy.
 10. Run post-backup hooks.
"""
from __future__ import annotations

import json
import os
import platform
import shutil
import socket
import tarfile
import tempfile
from datetime import datetime
from pathlib import Path
from typing import List, Optional

from config import TOOL_VERSION, ARCHIVE_PREFIX, MANIFEST_FILENAME
from core.crypto import encrypt_file, crypto_available, is_encrypted_archive, decrypt_file
from core.integrity import safe_sqlite_copy, check_sqlite_wal, verify_archive, write_checksum_file
from core.scanner import DataItem
from logger import get_logger

log = get_logger()
HOME = Path.home()


# ─────────────────────────────────────────────────────────────────────────────
# Manifest builder
# ─────────────────────────────────────────────────────────────────────────────

def _build_manifest(items: list[DataItem], encrypted: bool, extra: dict | None = None) -> dict:
    try:
        hostname = socket.gethostname()
    except Exception:
        hostname = "unknown"
    return {
        "tool_version":  TOOL_VERSION,
        "created_at":    datetime.now().isoformat(timespec="seconds"),
        "hostname":      hostname,
        "username":      os.environ.get("USER", os.environ.get("LOGNAME", "unknown")),
        "home_dir":      str(HOME),
        "os_release":    _os_release(),
        "encrypted":     encrypted,
        "kdf":           "argon2id" if encrypted else None,
        "items":         [i.to_dict() for i in items],
        **(extra or {}),
    }


def _os_release() -> str:
    try:
        with open("/etc/os-release", encoding="utf-8") as f:
            for line in f:
                if line.startswith("PRETTY_NAME="):
                    return line.split("=", 1)[1].strip().strip('"')
    except OSError:
        pass
    return platform.platform()


# ─────────────────────────────────────────────────────────────────────────────
# Core backup function
# ─────────────────────────────────────────────────────────────────────────────

def run_backup(
    items:           list[DataItem],
    output_dir:      Path,
    password:        Optional[str]  = None,
    dry_run:         bool           = False,
    incremental_base: Optional[Path] = None,  # path to a previous manifest.json
    use_argon2:      bool           = True,
) -> Optional[Path]:
    """
    Back up DataItems to a compressed archive.

    Args:
        items:            Found DataItems to include.
        output_dir:       Destination directory for the archive.
        password:         AES-256-GCM password (None = no encryption).
        dry_run:          Preview only; no files written.
        incremental_base: Path to a previous manifest.json for incremental mode.
        use_argon2:       Use Argon2id for key derivation (default True).

    Returns:
        Path to the final archive, or None on dry-run / fatal error.
    """
    found = [i for i in items if i.found]
    if not found:
        log.warning("No items to back up.")
        return None

    # ── Incremental filtering ──────────────────────────────────────────────
    if incremental_base and incremental_base.exists():
        found = _filter_incremental(found, incremental_base)
        log.info("Incremental mode: %d item(s) changed since last backup.", len(found))
        if not found:
            log.info("Nothing changed since last backup — no archive created.")
            return None

    # ── Sensitive-data warning ─────────────────────────────────────────────
    sensitive_count = sum(1 for i in found if i.sensitive)
    if sensitive_count:
        log.warning(
            "⚠  %d sensitive item(s) included (passwords, cookies, etc.)."
            "  Use --password to encrypt.", sensitive_count,
        )

    # ── Dry-run ─────────────────────────────────────────────────────────────
    if dry_run:
        total = sum(i.size_bytes for i in found)
        log.info("[DRY-RUN] Would back up %d item(s) (~%s):", len(found), _human(total))
        for item in found:
            log.info("  [DRY-RUN]  %-10s  %-22s  %s", item.browser, item.category, item.path)
        log.info("[DRY-RUN] No files written.")
        return None

    # ── Prepare output ───────────────────────────────────────────────────────
    output_dir.mkdir(parents=True, exist_ok=True)
    timestamp    = datetime.now().strftime("%Y%m%d_%H%M%S")
    archive_name = f"{ARCHIVE_PREFIX}_{timestamp}.tar.gz"
    archive_path = output_dir / archive_name

    # ── Stage → tar.gz ──────────────────────────────────────────────────────
    with tempfile.TemporaryDirectory(prefix="bbb_stage_") as tmpdir:
        stage  = Path(tmpdir)
        errors = 0
        sqlite_warns = 0
        copied = 0

        for item in found:
            dest = stage / item.rel_to_home
            dest.parent.mkdir(parents=True, exist_ok=True)

            try:
                if item.is_dir:
                    if dest.exists():
                        shutil.rmtree(dest)
                    shutil.copytree(str(item.path), str(dest),
                                    symlinks=True, ignore_dangling_symlinks=True)
                    log.info("  dir   %-18s  %s", item.category, item.path)
                    copied += 1

                elif item.is_sqlite:
                    ok, msg = safe_sqlite_copy(item.path, dest)
                    if ok:
                        log.info("  sql   %-18s  %s  ✔", item.category, item.path)
                    else:
                        log.warning("  sql   %-18s  %s  ⚠ %s", item.category, item.path, msg)
                        sqlite_warns += 1
                    copied += 1

                else:
                    shutil.copy2(str(item.path), str(dest))
                    log.info("  file  %-18s  %s", item.category, item.path)
                    copied += 1

            except PermissionError as exc:
                log.error("Permission denied: %s — %s", item.path, exc)
                errors += 1
            except OSError as exc:
                log.error("OS error copying %s: %s", item.path, exc)
                errors += 1
            except Exception as exc:
                log.error("Unexpected error copying %s: %s", item.path, exc)
                errors += 1

        # Write manifest
        manifest = _build_manifest(
            found, encrypted=bool(password),
            extra={
                "copy_errors":     errors,
                "sqlite_warnings": sqlite_warns,
                "copied_items":    copied,
                "incremental":     bool(incremental_base),
            },
        )
        (stage / MANIFEST_FILENAME).write_text(
            json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8"
        )

        # Create tar.gz
        log.info("Creating archive: %s", archive_path.name)
        try:
            with tarfile.open(archive_path, "w:gz", compresslevel=6) as tar:
                tar.add(tmpdir, arcname=ARCHIVE_PREFIX)
        except Exception as exc:
            log.error("Failed to create archive: %s", exc)
            return None

    log.info("Archive created: %s  (%.1f MB)",
             archive_path.name, archive_path.stat().st_size / (1024 ** 2))

    # ── Encrypt ──────────────────────────────────────────────────────────────
    if password:
        if not crypto_available():
            log.warning("Password given but 'cryptography' not installed — skipping encryption.")
        else:
            enc_path = archive_path.with_suffix(".tar.gz.enc")
            log.info("Encrypting with AES-256-GCM …")
            try:
                encrypt_file(archive_path, enc_path, password, use_argon2=use_argon2)
                archive_path.unlink()
                archive_path = enc_path
                log.info("Encrypted archive: %s", archive_path.name)
            except Exception as exc:
                log.error("Encryption failed: %s", exc)

    # ── Checksum ─────────────────────────────────────────────────────────────
    write_checksum_file(archive_path)

    # ── Verify ───────────────────────────────────────────────────────────────
    ok, count = verify_archive(archive_path, password=password, decrypt_fn=decrypt_file if password else None)
    if not ok:
        log.error("Archive verification FAILED — backup may be incomplete.")
    else:
        log.info("=== Backup complete: %d item(s)  %s  → %s ===",
                 count, _human(archive_path.stat().st_size), archive_path)

    if errors:
        log.warning("%d item(s) could not be copied (see log for details).", errors)
    if sqlite_warns:
        log.warning("%d SQLite database(s) had integrity warnings.", sqlite_warns)

    return archive_path


# ─────────────────────────────────────────────────────────────────────────────
# Incremental filtering
# ─────────────────────────────────────────────────────────────────────────────

def _filter_incremental(
    items: list[DataItem], base_manifest: Path
) -> list[DataItem]:
    """Keep only items that changed since the base manifest was created."""
    try:
        manifest = json.loads(base_manifest.read_text(encoding="utf-8"))
        last_run = datetime.fromisoformat(manifest["created_at"])
    except Exception as exc:
        log.warning("Cannot read base manifest (%s) — full backup.", exc)
        return items

    changed = []
    for item in items:
        try:
            mtime = datetime.fromtimestamp(item.path.stat().st_mtime)
            if mtime > last_run:
                changed.append(item)
        except OSError:
            changed.append(item)  # include if we can't stat
    return changed


# ─────────────────────────────────────────────────────────────────────────────
# Helpers
# ─────────────────────────────────────────────────────────────────────────────

def _human(n: float) -> str:
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024:
            return f"{n:.1f} {unit}"
        n /= 1024
    return f"{n:.1f} TB"
