"""logger.py — Dual console+file logger."""
from __future__ import annotations
import logging, sys
from pathlib import Path
from config import LOG_FILENAME

_RESET = "\033[0m"; _BOLD = "\033[1m"; _RED = "\033[31m"
_YELLOW = "\033[33m"; _CYAN = "\033[36m"; _DIM = "\033[2m"
_COLOURS = {"DEBUG":_DIM,"INFO":_CYAN,"WARNING":_YELLOW,"ERROR":_RED,"CRITICAL":_BOLD+_RED}

class _ColourFmt(logging.Formatter):
    _USE = sys.stdout.isatty()
    def format(self, r):
        msg = super().format(r)
        if self._USE:
            col = _COLOURS.get(r.levelname,"")
            msg = msg.replace(r.levelname, f"{col}{r.levelname:<8}{_RESET}", 1)
        return msg

def setup_logging(verbose: bool = False, log_file: Path = Path(LOG_FILENAME)) -> logging.Logger:
    logger = logging.getLogger("browser_backup")
    if logger.handlers:
        return logger
    logger.setLevel(logging.DEBUG)
    fmt_f = logging.Formatter("%(asctime)s  %(levelname)-8s  %(message)s", "%Y-%m-%d %H:%M:%S")
    fmt_c = _ColourFmt("%(asctime)s  %(levelname)s  %(message)s", "%H:%M:%S")
    try:
        fh = logging.FileHandler(log_file, encoding="utf-8")
        fh.setLevel(logging.DEBUG); fh.setFormatter(fmt_f); logger.addHandler(fh)
    except OSError as e:
        print(f"[WARN] Cannot open log {log_file}: {e}", file=sys.stderr)
    ch = logging.StreamHandler(sys.stdout)
    ch.setLevel(logging.DEBUG if verbose else logging.INFO)
    ch.setFormatter(fmt_c); logger.addHandler(ch)
    return logger

def get_logger() -> logging.Logger:
    return logging.getLogger("browser_backup")
