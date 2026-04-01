"""test_discovery.py — DeepScanner Phase 1 (template paths)."""
import pytest
from pathlib import Path
from unittest.mock import patch


def test_template_discovery(tmp_home, monkeypatch):
    monkeypatch.setattr("discovery.deep_scan.HOME", tmp_home)
    from browsers import get_adapter
    from discovery.deep_scan import DeepScanner
    adapter = get_adapter("chrome")
    scanner = DeepScanner(adapter, max_depth=4, timeout=10)
    scanner._phase1_templates()
    found_paths = [r.path for r in scanner._found]
    chrome_root = tmp_home / ".config" / "google-chrome"
    assert chrome_root in found_paths


def test_no_roots_for_absent_browser(tmp_path, monkeypatch):
    monkeypatch.setattr("discovery.deep_scan.HOME", tmp_path)
    from browsers import get_adapter
    from discovery.deep_scan import DeepScanner
    adapter = get_adapter("opera")
    scanner = DeepScanner(adapter, max_depth=2, timeout=5)
    scanner._phase1_templates()
    assert scanner._found == []
