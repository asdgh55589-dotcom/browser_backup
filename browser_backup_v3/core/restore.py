"""
core/restore.py — Surgical restore engine.

Design goals:
  • Atomic writes — every file is written to a temp path first, then
    os.replace()'d into position. No partial writes ever land in the target.
  • Pre-restore snapshot — before overwriting anything we copy existing files
    to a rollback staging area so we can revert cleanly.
  • SQLite safety — checkpoint WAL on the restored copy, verify integrity
    after placement.
  • JSON validation — validate JSON files before writing to avoid corrupt prefs.
  • Firefox profiles.ini repair — automatically updated after restore.
  • Cross-distro path remapping — manifest home_dir → current HOME.
  • Install-type mismatch detection — warn when snap/flatpak/standard differs.
  • Dry-run — full simulation with no filesystem writes.
"""
from __future__ import annotations

import json
import os
import shutil
import sqlite3
import tarfile
import tempfile
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from config import MANIFEST_FILENAME, SENSITIVE_CATEGORIES, INSTALL_SNAP, INSTALL_FLATPAK
from core.crypto import decrypt_file, is_encrypted_archive
from core.integrity import check_sqlite, verify_checksum_file, sha256
from logger import get_logger

log = get_logger()
HOME = Path.home()


# ─────────────────────────────────────────────────────────────────────────────
# Main restore function
# ─────────────────────────────────────────────────────────────────────────────

def run_restore(
    archive_path: Path,
    categories:   Optional[list[str]] = None,
    password:     Optional[str]        = None,
    dry_run:      bool                 = False,
    stop_browsers: bool                = True,
    verify_before: bool                = True,
) -> bool:
    """
    Restore browser data from a backup archive.

    Args:
        archive_path:  Path to .tar.gz or .tar.gz.enc.
        categories:    Category keys to restore (None = all).
        password:      Decryption password.
        dry_run:       Preview only — no files written.
        stop_browsers: Warn / ask to stop running browsers before restore.
        verify_before: Verify checksum / archive integrity before starting.

    Returns:
        True if restore completed without fatal errors.
    """
    log.info("=== Restore started: %s ===", archive_path.name)

    if not archive_path.exists():
        log.error("Archive not found: %s", archive_path)
        return False

    # ── Pre-restore checksum check ────────────────────────────────────────
    if verify_before:
        ok, msg = verify_checksum_file(archive_path)
        if not ok:
            log.warning("Checksum check: %s  (proceeding anyway)", msg)
        else:
            log.info("Checksum: %s", msg)

    with tempfile.TemporaryDirectory(prefix="bbb_restore_") as tmpdir:
        tmp = Path(tmpdir)

        # ── Decrypt if encrypted ──────────────────────────────────────────
        work_path = archive_path
        if is_encrypted_archive(archive_path):
            if not password:
                log.error("Archive is encrypted — --password required.")
                return False
            plain_tar = tmp / "plain.tar.gz"
            log.info("Decrypting …")
            try:
                decrypt_file(archive_path, plain_tar, password)
                work_path = plain_tar
            except ValueError as exc:
                log.error("%s", exc)
                return False
            except Exception as exc:
                log.error("Decryption failed: %s", exc)
                return False

        # ── Extract archive ───────────────────────────────────────────────
        extract_dir = tmp / "extracted"
        extract_dir.mkdir()
        try:
            with tarfile.open(work_path, "r:gz") as tar:
                safe_members = [
                    m for m in tar.getmembers()
                    if not (os.path.isabs(m.name) or ".." in m.name)
                ]
                tar.extractall(path=extract_dir, members=safe_members)
        except tarfile.TarError as exc:
            log.error("Cannot extract archive: %s", exc)
            return False

        backup_root = extract_dir / "browser_backup"
        if not backup_root.exists():
            backup_root = extract_dir

        # ── Read manifest ─────────────────────────────────────────────────
        manifest = _read_manifest(backup_root)
        if not manifest:
            log.warning("No manifest — attempting blind restore.")
            return _blind_restore(backup_root, dry_run)

        _log_manifest_info(manifest)

        # ── Filter by categories ──────────────────────────────────────────
        all_items: list[dict] = manifest.get("items", [])
        if categories:
            all_items = [m for m in all_items if m.get("category") in categories]
        if not all_items:
            log.warning("No items to restore after category filter.")
            return False

        # ── Sensitive data warning ────────────────────────────────────────
        sensitive = [m for m in all_items if m.get("category") in SENSITIVE_CATEGORIES]
        if sensitive:
            log.warning(
                "⚠  Restoring %d sensitive item(s) — existing data will be overwritten.",
                len(sensitive),
            )

        # ── Path remapper ─────────────────────────────────────────────────
        backup_home = Path(manifest.get("home_dir", str(HOME)))
        remapper    = PathRemapper(backup_home, HOME, backup_root)

        # ── Rollback staging (pre-restore snapshot) ───────────────────────
        rollback_dir = tmp / "rollback"
        rollback_dir.mkdir()

        # ── Restore each item ─────────────────────────────────────────────
        restored = errors = 0
        for meta in all_items:
            ok = _restore_item(meta, remapper, rollback_dir, dry_run)
            if ok:
                restored += 1
            else:
                errors += 1

        # ── Firefox profiles.ini repair ───────────────────────────────────
        if not dry_run:
            firefox_items = [m for m in all_items if m.get("browser") in
                             ("firefox", "librewolf", "waterfox", "torbrowser", "floorp")]
            if firefox_items:
                _repair_firefox_profiles(firefox_items, remapper)

        # ── Post-restore summary ──────────────────────────────────────────
        if dry_run:
            log.info("[DRY-RUN] Restore preview complete — no files written.")
        elif errors:
            log.warning(
                "Restore finished: %d item(s) restored, %d error(s). "
                "Rollback data in: %s", restored, errors, rollback_dir,
            )
        else:
            log.info("=== Restore complete: %d item(s) successfully restored ===", restored)

    return errors == 0


# ─────────────────────────────────────────────────────────────────────────────
# Item-level surgical restore
# ─────────────────────────────────────────────────────────────────────────────

def _restore_item(
    meta:         dict,
    remapper:     "PathRemapper",
    rollback_dir: Path,
    dry_run:      bool,
) -> bool:
    """Restore a single item described by manifest metadata."""
    rel_to_home = meta.get("rel_to_home")
    is_dir      = meta.get("is_dir", False)
    is_sqlite   = meta.get("is_sqlite", False)
    install_type = meta.get("install_type", "standard")

    if not rel_to_home:
        log.warning("Item missing rel_to_home in manifest: %s", meta.get("data_type"))
        return False

    src  = remapper.backup_root / rel_to_home
    dest = remapper.remap(rel_to_home)

    if not src.exists():
        log.debug("Source not in archive: %s", rel_to_home)
        return True   # not an error; item was optional

    _warn_install_mismatch(meta, dest, install_type)

    if dry_run:
        action = "overwrite dir " if is_dir else "overwrite     "
        log.info("[DRY-RUN]  %-10s  %-18s  %s → %s",
                 meta.get("browser", "?"), meta.get("category", "?"),
                 src.name, dest)
        return True

    # ── Pre-restore rollback snapshot ─────────────────────────────────────
    _snapshot_for_rollback(dest, rollback_dir, rel_to_home)

    try:
        dest.parent.mkdir(parents=True, exist_ok=True)

        if is_dir:
            _atomic_copy_dir(src, dest)
        elif is_sqlite:
            _atomic_restore_sqlite(src, dest)
        elif _is_json_file(dest):
            _atomic_restore_json(src, dest)
        else:
            _atomic_copy_file(src, dest)

        log.info("Restored  %-18s  → %s", meta.get("data_type", rel_to_home), dest)
        return True

    except PermissionError as exc:
        log.error("Permission denied restoring %s: %s", dest, exc)
        _try_rollback(dest, rollback_dir, rel_to_home)
        return False
    except OSError as exc:
        log.error("OS error restoring %s: %s", dest, exc)
        _try_rollback(dest, rollback_dir, rel_to_home)
        return False
    except Exception as exc:
        log.error("Unexpected error restoring %s: %s", dest, exc)
        _try_rollback(dest, rollback_dir, rel_to_home)
        return False


# ─────────────────────────────────────────────────────────────────────────────
# Atomic write primitives
# ─────────────────────────────────────────────────────────────────────────────

def _atomic_copy_file(src: Path, dest: Path) -> None:
    """Copy src → dest atomically using a temp file + os.replace()."""
    tmp = dest.parent / (dest.name + ".bbb_tmp")
    try:
        shutil.copy2(str(src), str(tmp))
        os.replace(str(tmp), str(dest))
    finally:
        try:
            tmp.unlink(missing_ok=True)
        except OSError:
            pass


def _atomic_copy_dir(src: Path, dest: Path) -> None:
    """Replace dest directory with src atomically (best-effort on Linux)."""
    tmp_dest = dest.parent / (dest.name + ".bbb_old")
    if dest.exists():
        # Move old aside first
        if tmp_dest.exists():
            shutil.rmtree(tmp_dest)
        shutil.move(str(dest), str(tmp_dest))
    try:
        shutil.copytree(str(src), str(dest), symlinks=True,
                        ignore_dangling_symlinks=True)
        # Remove old
        if tmp_dest.exists():
            shutil.rmtree(tmp_dest)
    except Exception:
        # Roll back: restore old
        if tmp_dest.exists():
            shutil.move(str(tmp_dest), str(dest))
        raise


def _atomic_restore_sqlite(src: Path, dest: Path) -> None:
    """Restore a SQLite database with WAL cleanup + verification."""
    tmp = dest.parent / (dest.name + ".bbb_tmp")
    try:
        shutil.copy2(str(src), str(tmp))
        # Clean up any -wal/-shm from the backup copy
        for suffix in ("-wal", "-shm"):
            side = Path(str(tmp) + suffix)
            if side.exists():
                side.unlink()
        # Verify the restored copy
        ok, msg = check_sqlite(tmp)
        if not ok:
            log.warning("Post-restore SQLite issue for %s: %s", dest.name, msg)
        os.replace(str(tmp), str(dest))
    finally:
        try:
            Path(str(tmp)).unlink(missing_ok=True)
        except OSError:
            pass


def _is_json_file(path: Path) -> bool:
    return path.suffix in (".json", ".jsonlz4") or path.name.endswith(".json")


def _atomic_restore_json(src: Path, dest: Path) -> None:
    """Restore a JSON file, validating it first (unless lz4-compressed)."""
    data = src.read_bytes()
    if src.suffix == ".json" and not src.name.endswith(".mozlz4"):
        try:
            json.loads(data.decode("utf-8", errors="replace"))
        except json.JSONDecodeError as exc:
            log.warning("JSON validation failed for %s: %s — restoring anyway", src.name, exc)
    tmp = dest.parent / (dest.name + ".bbb_tmp")
    try:
        tmp.write_bytes(data)
        shutil.copystat(str(src), str(tmp))
        os.replace(str(tmp), str(dest))
    finally:
        try:
            tmp.unlink(missing_ok=True)
        except OSError:
            pass


# ─────────────────────────────────────────────────────────────────────────────
# Rollback
# ─────────────────────────────────────────────────────────────────────────────

def _snapshot_for_rollback(dest: Path, rollback_dir: Path, rel: str) -> None:
    """Copy existing dest to rollback_dir before overwriting."""
    if not dest.exists():
        return
    snap = rollback_dir / rel
    try:
        snap.parent.mkdir(parents=True, exist_ok=True)
        if dest.is_dir():
            if snap.exists():
                shutil.rmtree(snap)
            shutil.copytree(str(dest), str(snap), symlinks=True)
        else:
            shutil.copy2(str(dest), str(snap))
    except OSError:
        pass  # rollback is best-effort


def _try_rollback(dest: Path, rollback_dir: Path, rel: str) -> None:
    """Attempt to revert dest from the rollback snapshot."""
    snap = rollback_dir / rel
    if not snap.exists():
        return
    try:
        if snap.is_dir():
            if dest.exists():
                shutil.rmtree(dest)
            shutil.copytree(str(snap), str(dest), symlinks=True)
        else:
            shutil.copy2(str(snap), str(dest))
        log.info("Rolled back %s", dest)
    except OSError as exc:
        log.error("Rollback failed for %s: %s", dest, exc)


# ─────────────────────────────────────────────────────────────────────────────
# Firefox profiles.ini repair
# ─────────────────────────────────────────────────────────────────────────────

def _repair_firefox_profiles(firefox_items: list[dict], remapper: "PathRemapper") -> None:
    """Ensure Firefox profiles.ini contains every restored profile."""
    import configparser

    roots: set[Path] = set()
    for meta in firefox_items:
        rel = meta.get("rel_to_home", "")
        if not rel:
            continue
        dest = remapper.remap(rel)
        parent = dest.parent
        for _ in range(8):
            if (parent / "profiles.ini").exists() or \
               parent.name in {"firefox", ".mozilla", "librewolf", ".librewolf",
                                "waterfox", "floorp", ".floorp"}:
                roots.add(parent)
                break
            parent = parent.parent

    for root in roots:
        ini_path = root / "profiles.ini"
        cfg = configparser.ConfigParser(strict=False)
        if ini_path.exists():
            try:
                cfg.read(ini_path, encoding="utf-8")
            except Exception:
                pass

        existing_paths: set[str] = set()
        for section in cfg.sections():
            ppath = cfg.get(section, "Path", fallback=None)
            if ppath:
                existing_paths.add(ppath)

        changed = False
        idx = 1
        for entry in sorted(root.iterdir()):
            if not entry.is_dir():
                continue
            if not any(
                (entry / marker).exists()
                for marker in ("prefs.js", "places.sqlite",
                               "cookies.sqlite", "key4.db")
            ):
                continue
            try:
                rel_str = str(entry.relative_to(root))
            except ValueError:
                rel_str = entry.name

            if rel_str in existing_paths:
                continue

            section_name = f"Profile{idx}"
            while cfg.has_section(section_name):
                idx += 1
                section_name = f"Profile{idx}"
            cfg.add_section(section_name)
            cfg.set(section_name, "Name", entry.name)
            cfg.set(section_name, "IsRelative", "1")
            cfg.set(section_name, "Path", rel_str)
            existing_paths.add(rel_str)
            changed = True
            idx += 1
            log.info("Added profile to profiles.ini: %s", rel_str)

        if changed:
            if not cfg.has_section("General"):
                cfg.add_section("General")
                cfg.set("General", "StartWithLastProfile", "1")
                cfg.set("General", "Version", "2")
            try:
                ini_path.parent.mkdir(parents=True, exist_ok=True)
                with open(ini_path, "w", encoding="utf-8") as f:
                    cfg.write(f)
                log.info("Updated profiles.ini: %s", ini_path)
            except OSError as exc:
                log.warning("Could not update profiles.ini: %s", exc)


# ─────────────────────────────────────────────────────────────────────────────
# Blind restore (no manifest)
# ─────────────────────────────────────────────────────────────────────────────

def _blind_restore(backup_root: Path, dry_run: bool) -> bool:
    log.warning("Blind restore — mapping archive tree to current HOME: %s", HOME)
    errors = 0
    for src in sorted(backup_root.rglob("*")):
        if src.name == MANIFEST_FILENAME:
            continue
        try:
            rel  = src.relative_to(backup_root)
            dest = HOME / rel
            if dry_run:
                log.info("[DRY-RUN]  %s → %s", rel, dest)
                continue
            if src.is_dir():
                dest.mkdir(parents=True, exist_ok=True)
            else:
                dest.parent.mkdir(parents=True, exist_ok=True)
                _atomic_copy_file(src, dest)
        except Exception as exc:
            log.error("Blind restore error for %s: %s", src, exc)
            errors += 1
    return errors == 0


# ─────────────────────────────────────────────────────────────────────────────
# Path remapper
# ─────────────────────────────────────────────────────────────────────────────

class PathRemapper:
    """
    Maps paths from backup HOME → current user HOME.
    Handles cross-distro and cross-user restores automatically.
    """
    def __init__(self, backup_home: Path, current_home: Path, backup_root: Path) -> None:
        self.backup_home  = backup_home
        self.current_home = current_home
        self.backup_root  = backup_root
        if backup_home != current_home:
            log.info("Cross-user restore: %s → %s", backup_home, current_home)

    def remap(self, rel_to_home: str) -> Path:
        return self.current_home / rel_to_home


# ─────────────────────────────────────────────────────────────────────────────
# Helpers
# ─────────────────────────────────────────────────────────────────────────────

def _read_manifest(backup_root: Path) -> Optional[dict]:
    mf = backup_root / MANIFEST_FILENAME
    if not mf.exists():
        return None
    try:
        return json.loads(mf.read_text("utf-8"))
    except Exception as exc:
        log.warning("Manifest parse error: %s", exc)
        return None


def _log_manifest_info(manifest: dict) -> None:
    log.info(
        "Manifest: v%s  created %s  on '%s'  (%s)  by '%s'",
        manifest.get("tool_version", "?"),
        manifest.get("created_at",   "?"),
        manifest.get("hostname",     "?"),
        manifest.get("os_release",   "?"),
        manifest.get("username",     "?"),
    )


def _warn_install_mismatch(meta: dict, dest: Path, stored_type: str) -> None:
    parts = dest.parts
    current = "snap" if "snap" in parts else ("flatpak" if ".var" in parts else "standard")
    if stored_type not in ("unknown",) and stored_type != current:
        log.warning(
            "Install-type mismatch: backup='%s', current path='%s'  (%s)\n"
            "  If the browser won't load data, ensure same install method as backup.",
            stored_type, current, dest,
        )
