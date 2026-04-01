"""
settings.py — TOML-based configuration file management.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

_DEFAULTS: dict[str, Any] = {
    "output_dir":          "~/browser_backups",
    "compression_level":   6,
    "retention_keep":      10,
    "retention_days":      30,
    "default_categories":  [],
    "default_browsers":    [],
    "auto_encrypt":        False,
    "deep_scan":           True,
    "deep_scan_full":      False,
    "scan_depth":          10,
    "scan_timeout":        120.0,
    "backend":             "local",
    "s3_bucket":           "",
    "s3_prefix":           "browser_backups/",
    "sftp_host":           "",
    "sftp_user":           "",
    "sftp_remote_dir":     "~/browser_backups",
    "notify":              True,
    "log_level":           "INFO",
    "pre_backup_hook":     "",
    "post_backup_hook":    "",
    "pre_restore_hook":    "",
    "post_restore_hook":   "",
}

_CONFIG_DIR  = Path.home() / ".config" / "browser_backup"
_CONFIG_FILE = _CONFIG_DIR / "settings.toml"


def load_settings(path: Path | None = None) -> dict[str, Any]:
    """Load settings from TOML file, falling back to defaults."""
    cfg = dict(_DEFAULTS)
    f = path or _CONFIG_FILE
    if not f.exists():
        return cfg
    try:
        import tomllib  # Python 3.11+
    except ImportError:
        try:
            import tomli as tomllib  # pip install tomli
        except ImportError:
            return cfg
    try:
        user = tomllib.loads(f.read_text(encoding="utf-8"))
        cfg.update(user)
    except Exception:
        pass
    return cfg


def save_default_settings(path: Path | None = None) -> None:
    """Write a commented default settings file."""
    f = path or _CONFIG_FILE
    f.parent.mkdir(parents=True, exist_ok=True)
    lines = ["# Browser Backup settings\n"]
    for k, v in _DEFAULTS.items():
        if isinstance(v, str):
            lines.append(f'{k} = "{v}"\n')
        elif isinstance(v, list):
            lines.append(f"{k} = []\n")
        else:
            lines.append(f"{k} = {str(v).lower()}\n")
    f.write_text("".join(lines), encoding="utf-8")
