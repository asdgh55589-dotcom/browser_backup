"""tests/test_deep_scan.py — DeepScanner unit tests."""
import sys; sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent.parent))
import pytest
from pathlib import Path
from browsers import get_adapter
from discovery.deep_scan import DeepScanner


def test_phase1_finds_chrome_root(fake_chrome_root, monkeypatch):
    monkeypatch.setattr("discovery.deep_scan.HOME", fake_chrome_root.parent.parent)
    adapter = get_adapter("chrome")
    scanner = DeepScanner(adapter, max_depth=5, timeout=10)
    # Manually probe
    scanner._add(fake_chrome_root, "standard")
    assert len(scanner._found) == 1
    assert scanner._found[0].install_type == "standard"


def test_phase1_firefox(fake_firefox_root, monkeypatch):
    monkeypatch.setattr("discovery.deep_scan.HOME", fake_firefox_root.parent.parent)
    adapter = get_adapter("firefox")
    scanner = DeepScanner(adapter, max_depth=5, timeout=10)
    scanner._add(fake_firefox_root, "standard")
    assert len(scanner._found) == 1


def test_dedup(fake_chrome_root, monkeypatch):
    monkeypatch.setattr("discovery.deep_scan.HOME", fake_chrome_root.parent.parent)
    adapter = get_adapter("chrome")
    scanner = DeepScanner(adapter, max_depth=5, timeout=10)
    scanner._add(fake_chrome_root, "standard")
    scanner._add(fake_chrome_root, "standard")  # duplicate
    assert len(scanner._found) == 1
