"""ui.py — Interactive terminal UI."""
from __future__ import annotations
import sys
from pathlib import Path
from typing import Dict, List, Optional

from config import CATEGORIES, SENSITIVE_CATEGORIES
from core.scanner import DataItem

_TTY = sys.stdout.isatty()
_R  = "\033[0m"  if _TTY else ""; _B  = "\033[1m"  if _TTY else ""
_D  = "\033[2m"  if _TTY else ""; _C  = "\033[36m" if _TTY else ""
_G  = "\033[32m" if _TTY else ""; _Y  = "\033[33m" if _TTY else ""
_RE = "\033[31m" if _TTY else ""; _BH = "\033[44m" if _TTY else ""

def _hr(c="─",w=80): return c*w
def _human(n):
    for u in ("B","KB","MB","GB"):
        if n<1024: return f"{n:.1f} {u}"
        n/=1024
    return f"{n:.1f} TB"
def _shorten(s,mx): return s if len(s)<=mx else "…"+s[-(mx-1):]

def print_banner():
    print()
    for line in [""," 🗄  Browser Backup & Restore  —  v3.0.0"," Chrome·Edge·Brave·Opera·Vivaldi·Firefox·LibreWolf·Waterfox·Tor·Floorp",""]:
        print(f"{_BH}{_B}{line:^80}{_R}")
    print()

def select_browsers(available: Optional[List[str]] = None) -> List[str]:
    from browsers import all_adapters
    adapters = [a for a in all_adapters() if available is None or a.key in available]
    print(f"\n{_B}━━  Select Browser(s)  ━━{_R}")
    print(f"{_D}Numbers separated by commas, or 0 for all.{_R}\n")
    for i,a in enumerate(adapters,1):
        print(f"  {_C}{i}{_R}.  {a.emoji}  {_B}{a.display_name}{_R}")
    print(f"\n  {_C}0{_R}.  ALL")
    while True:
        try: raw = input(f"\n{_G}›{_R} Choice: ").strip()
        except (EOFError,KeyboardInterrupt): print(); sys.exit(0)
        if raw=="0": return [a.key for a in adapters]
        sel=[]; ok=True
        for p in raw.split(","):
            p=p.strip()
            if not p.isdigit(): print(f"  {_RE}✘  '{p}' not a number{_R}"); ok=False; break
            idx=int(p)
            if not(1<=idx<=len(adapters)): print(f"  {_RE}✘  {idx} out of range{_R}"); ok=False; break
            k=adapters[idx-1].key
            if k not in sel: sel.append(k)
        if ok and sel:
            names=", ".join(f"{a.emoji} {a.display_name}" for a in adapters if a.key in sel)
            print(f"\n  {_G}✔{_R}  {_B}{names}{_R}"); return sel

def select_categories(grouped: Dict[str,List[DataItem]]) -> List[str]:
    keys=list(grouped.keys())
    print(f"\n{_B}━━  Select Data Categories  ━━{_R}\n{_D}Numbers, or 0 for all.{_R}\n")
    for i,k in enumerate(keys,1):
        items=grouped[k]; size=sum(it.size_bytes for it in items)
        label=CATEGORIES.get(k,k); warn=f"  {_Y}⚠{_R}" if k in SENSITIVE_CATEGORIES else ""
        print(f"  {_C}{i:>2}{_R}.  {_B}{label:<32}{_R}  {_D}{len(items)} file(s)  {_human(size):<10}{_R}{warn}")
    print(f"\n  {_C} 0{_R}.  ALL")
    while True:
        try: raw = input(f"\n{_G}›{_R} Choice: ").strip()
        except (EOFError,KeyboardInterrupt): print(); sys.exit(0)
        if raw=="0": print(f"\n  {_G}✔{_R}  All {len(keys)} selected."); return keys
        sel=[]; ok=True
        for p in raw.split(","):
            p=p.strip()
            if not p.isdigit(): ok=False; break
            idx=int(p)
            if not(1<=idx<=len(keys)): ok=False; break
            if keys[idx-1] not in sel: sel.append(keys[idx-1])
        if ok and sel:
            print(f"\n  {_G}✔{_R}  {_B}{', '.join(CATEGORIES.get(k,k) for k in sel)}{_R}"); return sel

def display_scan_results(items:List[DataItem],show_missing:bool=False)->None:
    try: from tabulate import tabulate as _tab; _TAB=True
    except ImportError: _TAB=False
    by_b:Dict[str,List[DataItem]]={}
    for it in items: by_b.setdefault(it.browser,[]).append(it)
    for bkey,bitems in by_b.items():
        from browsers import get_adapter
        a=get_adapter(bkey); name=a.display_name if a else bkey; emoji=a.emoji if a else "🌐"
        found=[i for i in bitems if i.found]
        print(f"\n{_hr('═')}")
        if not found: print(f"  {emoji}  {_B}{name}{_R}  {_D}— not found{_R}"); continue
        total=sum(i.size_bytes for i in found)
        print(f"  {emoji}  {_B}{name}{_R}  {_D}({len(found)} items  •  {_human(total)}){_R}")
        print(_hr())
        by_c:Dict[str,List[DataItem]]={}
        for it in (bitems if show_missing else found): by_c.setdefault(it.category,[]).append(it)
        for cat in CATEGORIES:
            cat_items=by_c.get(cat)
            if not cat_items: continue
            label=CATEGORIES.get(cat,cat); warn=f" {_Y}⚠{_R}" if cat in SENSITIVE_CATEGORIES else ""
            print(f"\n  {_B}{label}{warn}{_R}")
            rows=[[f"  {it.data_type}",_shorten(str(it.path),50),it.size_human,it.profile,"dir" if it.is_dir else "file",f"{_G}✔{_R}" if it.found else f"{_D}✘{_R}"] for it in cat_items]
            hdrs=["  Item","Path","Size","Profile","Type",""]
            if _TAB: print(_tab(rows,headers=hdrs,tablefmt="simple"))
            else:
                for row in rows: print("  "+"  ".join(str(c) for c in row))
    print(f"\n{_hr('═')}\n")

def confirm(prompt:str,default:bool=True)->bool:
    hint="[Y/n]" if default else "[y/N]"
    try: raw=input(f"\n{_G}›{_R} {prompt} {_D}{hint}{_R}: ").strip().lower()
    except (EOFError,KeyboardInterrupt): print(); return False
    return default if not raw else raw in("y","yes")

def prompt_output_dir(default:Path)->Path:
    print(f"\n{_B}━━  Backup Destination  ━━{_R}\n  Default: {_C}{default}{_R}")
    try: raw=input(f"{_G}›{_R} Directory (Enter=default): ").strip()
    except (EOFError,KeyboardInterrupt): print(); return default
    return Path(raw).expanduser() if raw else default

def prompt_password(prompt:str="Encryption password (Enter to skip): ")->Optional[str]:
    import getpass
    try: pw=getpass.getpass(f"{_G}›{_R} {prompt}")
    except (EOFError,KeyboardInterrupt): print(); return None
    return pw.strip() or None

def prompt_scan_mode()->tuple:
    print(f"\n{_B}━━  Scan Mode  ━━{_R}")
    print(f"  1. Quick   — known paths only (seconds)")
    print(f"  2. Deep    — all phases + filesystem find (minutes)  {_G}recommended{_R}")
    print(f"  3. Full    — deep + complete HOME traversal (5+ min)")
    while True:
        try: raw=input(f"\n{_G}›{_R} Mode [2]: ").strip() or "2"
        except (EOFError,KeyboardInterrupt): print(); return True,False
        if raw=="1": return False,False
        if raw=="2": return True,False
        if raw=="3": return True,True
        print(f"  {_RE}✘  Enter 1, 2, or 3.{_R}")
