#!/usr/bin/env python3
"""list-characters.py — list character sheets of one campaign (ticket #12 catalog).

Defaults to the active campaign (ledger/LEDGER.md). One line per sheet: slug,
class/level, HP, status.

Usage:  python3 scripts/list-characters.py [campaign-slug]
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _ledger  # noqa: E402


def main() -> int:
    camp = sys.argv[1] if len(sys.argv) > 1 else _ledger.active_campaign()
    known = {slug for slug, _ in _ledger.campaigns()}
    if camp not in known:
        print(f"error: no campaign '{camp}' — run scripts/list-campaigns.py", file=sys.stderr)
        return 1
    sheets = _ledger.characters(camp)
    if not sheets:
        print(f"no characters in '{camp}' yet — create one with the create-character skill")
        return 1
    for path, meta in sheets:
        name = meta.get("name", path.stem)
        klass = meta.get("class", "?")
        if meta.get("archetype"):
            klass += f" ({meta['archetype']})"
        elif meta.get("domain"):
            klass += f" ({meta['domain']})"
        hp = meta.get("hp", {})
        hp_s = f"{hp.get('current', '?')}/{hp.get('max', '?')}" if isinstance(hp, dict) else "?"
        print(f"{path.stem:<28} {str(meta.get('race', '?')):<12} {klass:<22} "
              f"lvl={meta.get('level', '?'):<3} hp={hp_s:<8} status={meta.get('status', '?')}")
    print(f"\n{len(sheets)} character(s) in {camp}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
