# 🗄 Browser Backup & Restore v3

A professional Linux CLI tool for zero-loss backup and surgical restore of
browser data. Supports **10 browsers** across **Chromium** and **Firefox**
families with an 8-phase deep scanner that guarantees no data is missed.

---

## Supported Browsers

### Chromium Family (Blink engine)
| Browser | Key |
|---------|-----|
| Google Chrome | `chrome` |
| Microsoft Edge | `edge` |
| Brave Browser | `brave` |
| Opera / Opera GX | `opera` / `operagx` |
| Vivaldi | `vivaldi` |
| Chromium (open source) | `chromium` |

### Firefox Family (Gecko engine)
| Browser | Key |
|---------|-----|
| Mozilla Firefox | `firefox` |
| LibreWolf | `librewolf` |
| Waterfox | `waterfox` |
| Tor Browser | `torbrowser` |
| Floorp | `floorp` |

---

## Key Features

| Feature | Details |
|---------|---------|
| **8-phase deep scanner** | Template → XDG → Snap → Flatpak → /proc → AppImage → find → full HOME |
| **Zero data loss** | Full HOME traversal mode guarantees no profile is missed |
| **Surgical restore** | Atomic writes (temp+replace), per-file rollback, SQLite WAL checkpoint |
| **AES-256-GCM + Argon2id** | OWASP-recommended key derivation; PBKDF2 fallback |
| **Incremental backup** | Only back up files changed since last run |
| **25 data categories** | bookmarks, history, passwords, cookies, extensions, payment_methods, reading_list, tab_groups, sync_state, and more |
| **Retention policy** | Auto-delete old archives by count and/or age |
| **Storage backends** | Local, AWS S3, SFTP |
| **Backup catalog** | SQLite history of every backup and restore |
| **Cron scheduling** | One command to install daily auto-backup |
| **Pre/post hooks** | Run custom scripts at lifecycle points |
| **Desktop notifications** | libnotify / dbus integration |
| **Dry-run mode** | Preview all actions without touching any files |
| **Cross-distro restore** | Remaps HOME paths; Firefox profiles.ini auto-repaired |

---

## Installation

```bash
git clone <repo>
cd browser_backup_v3
pip install -r requirements.txt
```

Python 3.9+ required. No root/sudo needed.

---

## Quick Start

### Interactive wizard (recommended)
```bash
python main.py
```

### Deep scan only
```bash
# Fast (template paths only, seconds)
python main.py scan --browsers chrome,firefox

# Deep (all 7 phases, ~30 seconds) — default
python main.py scan

# Full (8th phase: walk entire HOME — may take minutes, zero loss)
python main.py scan --full
```

### Backup
```bash
# Back up everything (deep scan)
python main.py backup --output ~/backups

# Specific browsers
python main.py backup --output ~/backups --browsers chrome,brave

# Specific categories
python main.py backup --output ~/backups --categories passwords,bookmarks,cookies

# Encrypted with Argon2id
python main.py backup --output ~/backups --password "MyStr0ngPass!"

# Incremental (only changed files)
python main.py backup --output ~/backups --incremental

# With retention (keep 10 most recent, delete >30 days old)
python main.py backup --output ~/backups --keep-last 10 --keep-days 30

# Full HOME scan + encrypt + retention
python main.py backup --output ~/backups --full --password secret --keep-last 5

# Preview only
python main.py backup --dry-run
```

### Restore
```bash
# Restore all data
python main.py restore ~/backups/browser_backup_20240101_120000.tar.gz

# Restore encrypted archive
python main.py restore backup.tar.gz.enc --password "MyStr0ngPass!"

# Restore specific categories only
python main.py restore backup.tar.gz --items passwords,bookmarks,cookies

# Preview (no files written)
python main.py restore backup.tar.gz --dry-run
```

### History & scheduling
```bash
# View backup history
python main.py history

# Install daily cron job at 2:00 AM
python main.py schedule --cron "0 2 * * *" --output ~/backups

# Remove cron job
python main.py schedule --remove
```

---

## Scan Phases

The 8-phase deep scanner runs in order, accumulating results:

| Phase | What it does | Speed |
|-------|-------------|-------|
| 1. Template paths | Check all known standard/snap/flatpak/legacy paths | <1s |
| 2. XDG environment | Respect XDG_CONFIG_HOME, XDG_DATA_HOME overrides | <1s |
| 3. Snap enumeration | Walk ~/snap/\* dynamically | ~2s |
| 4. Flatpak enumeration | Walk ~/.var/app/\* dynamically | ~2s |
| 5. /proc inspection | Read cmdline of running browsers for --user-data-dir | <1s |
| 6. AppImage search | Probe $HOME/Applications and PATH for AppImage data dirs | ~3s |
| 7. find-based search | `find ~/` with marker files at depth 10 | ~20s |
| 8. Full HOME traversal | Walk every directory in HOME (opt-in: `--full`) | minutes |

---

## Data Categories (25)

| Key | Contents | Sensitive |
|-----|----------|-----------|
| `bookmarks` | Bookmarks, backups | |
| `history` | Browsing history, favicons, top sites | |
| `passwords` | Saved passwords, login data | ⚠ |
| `cookies` | Cookies, sessions, session storage | ⚠ |
| `settings` | Preferences, XUL store, handlers | |
| `extensions` | Extensions, extension data, IndexedDB | |
| `autofill` | Form history, autofill profiles | |
| `certificates` | HSTS, cert DBs, PKCS11, security modules | ⚠ |
| `storage` | LocalStorage, IndexedDB, Service Workers | |
| `themes` | Themes, cached theme packs | |
| `downloads` | Download history metadata | |
| `reading_list` | Chrome/Edge Reading List | |
| `tab_groups` | Tab group definitions | |
| `pinned_tabs` | Pinned tabs, current/last session | |
| `payment_methods` | Saved credit cards (Web Data) | ⚠ |
| `search_engines` | Custom search engines | |
| `spell_check` | Custom dictionary, persdict.dat | |
| `site_permissions` | Per-site permissions | |
| `notifications` | Notification preferences | |
| `sync_state` | Browser sync data | ⚠ |
| `profile_picture` | Profile avatar images | |
| `crash_reports` | Crash minidumps and reports | |
| `media_licenses` | GMP plugins, Widevine CDM | |
| `shortcuts` | Keyboard shortcut overrides | |
| `content_settings` | Per-site content settings | |

---

## Project Structure

```
browser_backup_v3/
├── main.py              — CLI entry point, all wizards, argument parser
├── config.py            — Global constants, category registry
├── settings.py          — TOML config file management
├── logger.py            — Dual console+file logger with colour
├── ui.py                — Interactive menus, tables, prompts
├── catalog.py           — SQLite backup history catalog
├── retention.py         — Archive retention policy
├── hooks.py             — Pre/post lifecycle hook runner
├── notify.py            — Desktop notification (libnotify/dbus)
├── scheduler.py         — Cron job install/remove
│
├── browsers/
│   ├── __init__.py      — Registers all adapters; get_adapter(), all_adapters()
│   ├── base.py          — BrowserAdapter ABC, DataItemDef, DiscoveredRoot
│   ├── chromium_base.py — Shared Chromium data items + ChromiumAdapter base
│   └── firefox_base.py  — Shared Firefox data items + FirefoxAdapter base
│
├── discovery/
│   ├── __init__.py
│   ├── deep_scan.py     — 8-phase DeepScanner engine
│   └── firefox_profiles.py — profiles.ini + installs.ini parser
│
├── core/
│   ├── __init__.py
│   ├── scanner.py       — DataItem collection from discovered roots
│   ├── backup.py        — Backup engine (stage → tar.gz → encrypt → verify)
│   ├── restore.py       — Surgical restore (atomic writes + rollback)
│   ├── crypto.py        — AES-256-GCM with Argon2id / PBKDF2
│   ├── integrity.py     — SQLite checks, WAL checkpoint, SHA-256
│   └── process_check.py — Detect running browsers
│
├── backends/
│   ├── __init__.py
│   └── base.py          — StorageBackend ABC + Local, S3, SFTP implementations
│
├── tests/               — pytest test suite
│   ├── conftest.py
│   ├── test_deep_scan.py
│   ├── test_scanner.py
│   ├── test_backup.py
│   ├── test_restore.py
│   ├── test_crypto.py
│   └── test_integrity.py
│
├── requirements.txt
└── README.md
```

---

## Adding a New Browser

```python
# In browsers/__init__.py — add one class:
class MyBrowserAdapter(ChromiumAdapter):   # or FirefoxAdapter
    key          = "mybrowser"
    display_name = "My Browser"
    emoji        = "🟣"
    process_names = ["mybrowser"]
    standard_paths = [".config/my-browser"]
    snap_hints    = ["my-browser"]
    flatpak_hints = ["com.example.mybrowser"]
    fs_markers    = ["Default/Preferences", "Local State"]

# Then add to _ALL_ADAPTERS list — that's it.
```

---

## Requirements

| Package | Purpose | Fallback |
|---------|---------|---------|
| `cryptography` | AES-256-GCM encryption | Archive saved unencrypted |
| `argon2-cffi` | Argon2id key derivation | Falls back to PBKDF2 |
| `tabulate` | Pretty scan tables | Plain text fallback |
| `psutil` | Browser process detection | Falls back to pgrep / /proc |
| `tomli` | TOML config (Python < 3.11) | Built-in in Python 3.11+ |
