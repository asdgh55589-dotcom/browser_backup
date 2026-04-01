#!/usr/bin/env python3
"""
main.py — Browser Backup & Restore v3.0 CLI entry point.

Interactive:  python main.py  |  python main.py --backup  |  python main.py --restore
Scripted:     python main.py scan|backup|restore|history|schedule  [options]
"""
from __future__ import annotations
import argparse, sys
from pathlib import Path

_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

import browsers  # registers all adapters
from config import CATEGORIES, BROWSER_REGISTRY
from logger import setup_logging, get_logger
from settings import load_settings
from ui import (print_banner, select_browsers, select_categories,
                display_scan_results, prompt_output_dir, prompt_password,
                confirm, prompt_scan_mode)
from discovery import deep_scan_browser
from discovery.deep_scan import DeepScanner
from core.scanner import scan_browser, group_by_category, summarise
from core.process_check import warn_if_running
from core.backup import run_backup
from core.restore import run_restore
from catalog import Catalog
from retention import apply_retention_policy
from hooks import run_pre_backup, run_post_backup, run_pre_restore, run_post_restore
from notify import notify_backup_complete, notify_restore_complete


def build_parser():
    p = argparse.ArgumentParser(prog="browser_backup",
        description="Back up and restore browser data on Linux.")
    p.add_argument("--backup",  action="store_true")
    p.add_argument("--restore", action="store_true")
    p.add_argument("--verbose", "-v", action="store_true")
    p.add_argument("--log-file", metavar="FILE", type=Path)
    sub = p.add_subparsers(dest="command")

    ps = sub.add_parser("scan")
    ps.add_argument("--browsers", metavar="LIST")
    ps.add_argument("--show-missing", action="store_true")
    ps.add_argument("--deep", action="store_true", default=True)
    ps.add_argument("--full", action="store_true")

    pb = sub.add_parser("backup")
    pb.add_argument("--output", "-o", metavar="DIR", type=Path,
                    default=Path.home() / "browser_backups")
    pb.add_argument("--browsers", metavar="LIST")
    pb.add_argument("--categories", metavar="LIST")
    pb.add_argument("--password", metavar="PASS")
    pb.add_argument("--dry-run", action="store_true")
    pb.add_argument("--deep", action="store_true", default=True)
    pb.add_argument("--full", action="store_true")
    pb.add_argument("--incremental", action="store_true")
    pb.add_argument("--no-argon2", action="store_true")
    pb.add_argument("--depth", type=int, default=10)

    pr = sub.add_parser("restore")
    pr.add_argument("archive", type=Path)
    pr.add_argument("--items", metavar="LIST")
    pr.add_argument("--password", metavar="PASS")
    pr.add_argument("--dry-run", action="store_true")

    ph = sub.add_parser("history")
    ph.add_argument("--limit", type=int, default=20)

    psc = sub.add_parser("schedule")
    psc.add_argument("--cron", default="0 2 * * *")
    psc.add_argument("--output", type=Path, default=Path.home()/"browser_backups")
    psc.add_argument("--remove", action="store_true")
    return p


def _discover_and_scan(keys, deep=True, full=False, depth=10, timeout=120.0):
    from browsers import get_adapter
    all_items = []
    for key in keys:
        adapter = get_adapter(key)
        if not adapter:
            get_logger().warning("Unknown browser: %s", key); continue
        warn_if_running(adapter)
        if deep:
            roots = deep_scan_browser(adapter, max_depth=depth, timeout=timeout,
                                       full_traversal=full)
        else:
            scanner = DeepScanner(adapter, max_depth=4, timeout=30)
            scanner._phase1_templates()
            roots = scanner._found
        if not roots:
            get_logger().warning("[%s] No data found.", key); continue
        items = scan_browser(adapter, roots)
        all_items.extend(items)
        s = summarise(items)
        get_logger().info("[%s] %d items (%s) in %d root(s)",
                          key, s["total_items"], _human(s["total_bytes"]), len(roots))
    return all_items


def cmd_scan(args) -> int:
    keys = _csv(getattr(args,"browsers",None)) or list(BROWSER_REGISTRY)
    print("\n  🔍  Scanning …\n")
    items = _discover_and_scan(keys, deep=getattr(args,"deep",True),
                               full=getattr(args,"full",False))
    display_scan_results(items, show_missing=getattr(args,"show_missing",False))
    return 0


def cmd_backup(args) -> int:
    cfg = load_settings()
    keys = _csv(getattr(args,"browsers",None)) or list(BROWSER_REGISTRY)
    cats = _csv(getattr(args,"categories",None))
    output_dir = args.output; password = getattr(args,"password",None)
    dry_run = getattr(args,"dry_run",False); deep = getattr(args,"deep",True)
    full = getattr(args,"full",False); inc = getattr(args,"incremental",False)
    use_argon2 = not getattr(args,"no_argon2",False)
    depth = getattr(args,"depth",10)

    run_pre_backup(cfg.get("pre_backup_hook",""), output_dir)
    all_items = _discover_and_scan(keys, deep=deep, full=full, depth=depth)
    found = [i for i in all_items if i.found]
    if cats: found = [i for i in found if i.category in cats]

    inc_base = None
    if inc:
        cat_obj = Catalog(); latest = cat_obj.latest_backup(); cat_obj.close()
        if latest: inc_base = Path(latest["archive"]).parent / "manifest.json"

    archive = run_backup(found, output_dir, password=password, dry_run=dry_run,
                         incremental_base=inc_base, use_argon2=use_argon2)
    if archive and not dry_run:
        from core.integrity import sha256
        cat_obj = Catalog()
        cat_obj.record_backup(archive, keys, cats or list(CATEGORIES),
                              encrypted=bool(password), incremental=inc,
                              checksum=sha256(archive))
        cat_obj.close()
        apply_retention_policy(output_dir, cfg.get("retention_keep",10),
                               cfg.get("retention_days",30))
        if cfg.get("notify",True): notify_backup_complete(archive, len(found))
        run_post_backup(cfg.get("post_backup_hook",""), archive)
    return 0 if (archive or dry_run) else 1


def cmd_restore(args) -> int:
    cfg = load_settings()
    cats = _csv(getattr(args,"items",None))
    run_pre_restore(cfg.get("pre_restore_hook",""), args.archive)
    ok = run_restore(args.archive, categories=cats,
                     password=getattr(args,"password",None),
                     dry_run=getattr(args,"dry_run",False))
    if ok and not getattr(args,"dry_run",False):
        cat_obj = Catalog(); cat_obj.record_restore(args.archive, cats or []); cat_obj.close()
        if cfg.get("notify",True): notify_restore_complete(0)
        run_post_restore(cfg.get("post_restore_hook",""))
    return 0 if ok else 1


def cmd_history(args) -> int:
    cat_obj = Catalog(); rows = cat_obj.list_backups(args.limit); cat_obj.close()
    if not rows: print("  No backup history found."); return 0
    print(f"\n  {'#':<4} {'Date':19} {'Archive':42} {'Size':10} Enc")
    print("  " + "─"*80)
    for r in rows:
        enc = "🔒" if r["encrypted"] else "  "
        print(f"  {r['id']:<4} {r['created_at']:19} {Path(r['archive']).name:<42} "
              f"{_human(r['archive_size']):<10} {enc}")
    print(); return 0


def cmd_schedule(args) -> int:
    from scheduler import install_cron_job, remove_cron_job, show_cron_status
    if args.remove: remove_cron_job()
    else:
        install_cron_job(schedule=args.cron, output_dir=args.output)
        s = show_cron_status()
        if s: print(f"\n  Cron: {s}\n")
    return 0


def interactive_backup() -> int:
    print(f"\n{'━'*60}\n  📦  BACKUP WIZARD\n{'━'*60}\n")
    browser_keys = select_browsers()
    deep, full   = prompt_scan_mode()
    print("\n  🔍  Scanning …\n")
    all_items    = _discover_and_scan(browser_keys, deep=deep, full=full)
    found        = [i for i in all_items if i.found]
    if not found: print("\n  No browser data found.\n"); return 1
    if confirm("Show detailed scan results?", default=False):
        display_scan_results(all_items)
    grouped = group_by_category(found)
    if not grouped: print("\n  No categories found.\n"); return 1
    sel_cats  = select_categories(grouped)
    sel_items = [i for i in found if i.category in sel_cats]
    total     = sum(i.size_bytes for i in sel_items)
    print(f"\n  {len(sel_items)} item(s) selected  (~{_human(total)})")
    output_dir = prompt_output_dir(Path.home() / "browser_backups")
    print("\n  🔒  AES-256-GCM encryption (Argon2id)")
    password = prompt_password("Password (Enter to skip): ")
    if password:
        pw2 = prompt_password("Confirm: ")
        if password != pw2: print("  Mismatch — no encryption."); password = None
    print(f"\n  Browsers  : {', '.join(browser_keys)}")
    print(f"  Categories: {', '.join(sel_cats)}")
    print(f"  Output    : {output_dir}")
    print(f"  Encrypted : {'yes' if password else 'no'}")
    if not confirm("Proceed?"): print("\n  Cancelled.\n"); return 0
    archive = run_backup(sel_items, output_dir, password=password)
    if archive:
        from core.integrity import sha256
        cfg = load_settings()
        cat_obj = Catalog()
        cat_obj.record_backup(archive, browser_keys, sel_cats,
                              encrypted=bool(password), checksum=sha256(archive))
        cat_obj.close()
        apply_retention_policy(output_dir, cfg.get("retention_keep",10),
                               cfg.get("retention_days",30))
    return 0 if archive else 1


def interactive_restore() -> int:
    print(f"\n{'━'*60}\n  🔄  RESTORE WIZARD\n{'━'*60}\n")
    default_dir = Path.home() / "browser_backups"
    _list_archives(default_dir)
    try: raw = input("\n  Archive path: ").strip()
    except (EOFError, KeyboardInterrupt): print(); return 0
    archive = Path(raw).expanduser()
    if not archive.exists(): print(f"\n  ✘  Not found: {archive}\n"); return 1
    password = None
    from core.crypto import is_encrypted_archive
    if is_encrypted_archive(archive):
        password = prompt_password("Decryption password: ")
        if not password: print("\n  Password required.\n"); return 1
    print("\n  Categories:"); [print(f"    {i:>2}. {v}") for i,(k,v) in enumerate(CATEGORIES.items(),1)]
    try: raw_c = input("\n  Categories (Enter=ALL): ").strip()
    except (EOFError, KeyboardInterrupt): print(); raw_c = ""
    categories = None
    if raw_c:
        ck = list(CATEGORIES.keys())
        sel = [ck[int(p)-1] for p in raw_c.split(",")
               if p.strip().isdigit() and 0 < int(p.strip()) <= len(ck)]
        if sel: categories = sel
    if not confirm("Proceed?"): print("\n  Cancelled.\n"); return 0
    ok = run_restore(archive, categories=categories, password=password)
    if ok:
        cat_obj = Catalog(); cat_obj.record_restore(archive, categories or []); cat_obj.close()
    return 0 if ok else 1


def _main_menu() -> int:
    print("  What would you like to do?\n")
    print("  1.  📦  Backup browser data")
    print("  2.  🔄  Restore browser data")
    print("  3.  🔍  Scan and view browser data")
    print("  4.  📋  View backup history")
    print("  5.  ❌  Exit\n")
    while True:
        try: choice = input("  › Your choice: ").strip()
        except (EOFError, KeyboardInterrupt): print(); return 0
        if choice == "1": return interactive_backup()
        if choice == "2": return interactive_restore()
        if choice == "3":
            keys = select_browsers(); deep, full = prompt_scan_mode()
            display_scan_results(_discover_and_scan(keys, deep=deep, full=full)); return 0
        if choice == "4":
            c = Catalog(); rows = c.list_backups(20); c.close()
            for r in rows: print(f"  {r['created_at']}  {'🔒' if r['encrypted'] else '  '}  {Path(r['archive']).name}")
            return 0
        if choice == "5": return 0
        print("  Please enter 1–5.")


def _csv(value):
    if not value: return None
    return [v.strip() for v in value.split(",") if v.strip()]

def _human(n):
    for u in ("B","KB","MB","GB"):
        if n < 1024: return f"{n:.1f} {u}"
        n /= 1024
    return f"{n:.1f} TB"

def _list_archives(d: Path):
    if not d.exists(): return
    archives = sorted(d.glob("browser_backup_*.tar.gz*"), reverse=True)
    if archives:
        print(f"\n  Found {len(archives)} backup(s) in {d}:")
        for a in archives[:10]: print(f"    •  {a.name}  ({a.stat().st_size/1024/1024:.1f} MB)")


def main() -> int:
    parser = build_parser(); args = parser.parse_args()
    setup_logging(verbose=getattr(args,"verbose",False), log_file=Path("browser_backup.log"))
    print_banner()
    if args.command == "scan":     return cmd_scan(args)
    if args.command == "backup":   return cmd_backup(args)
    if args.command == "restore":  return cmd_restore(args)
    if args.command == "history":  return cmd_history(args)
    if args.command == "schedule": return cmd_schedule(args)
    if getattr(args,"backup",False):  return interactive_backup()
    if getattr(args,"restore",False): return interactive_restore()
    return _main_menu()


if __name__ == "__main__":
    sys.exit(main())
