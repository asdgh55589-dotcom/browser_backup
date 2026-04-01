"""
hooks.py — Pre/post backup and restore shell-script hooks.
"""
from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Optional

from logger import get_logger

log = get_logger()


def _run(script: str, env_extra: dict | None = None) -> bool:
    if not script.strip():
        return True
    import os
    env = os.environ.copy()
    if env_extra:
        env.update({k: str(v) for k, v in env_extra.items()})
    try:
        result = subprocess.run(
            script, shell=True, env=env, timeout=120,
            capture_output=True, text=True,
        )
        if result.stdout:
            log.info("Hook stdout: %s", result.stdout.strip())
        if result.stderr:
            log.warning("Hook stderr: %s", result.stderr.strip())
        if result.returncode != 0:
            log.warning("Hook exited %d: %s", result.returncode, script)
            return False
        return True
    except subprocess.TimeoutExpired:
        log.error("Hook timed out: %s", script)
        return False
    except Exception as exc:
        log.error("Hook error: %s", exc)
        return False


def run_pre_backup(script: str, output_dir: Path) -> bool:
    return _run(script, {"BBB_OUTPUT_DIR": str(output_dir)})


def run_post_backup(script: str, archive: Path) -> bool:
    return _run(script, {
        "BBB_ARCHIVE":      str(archive),
        "BBB_ARCHIVE_SIZE": str(archive.stat().st_size if archive.exists() else 0),
    })


def run_pre_restore(script: str, archive: Path) -> bool:
    return _run(script, {"BBB_ARCHIVE": str(archive)})


def run_post_restore(script: str) -> bool:
    return _run(script)
