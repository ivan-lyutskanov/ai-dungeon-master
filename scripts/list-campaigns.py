#!/usr/bin/env python3
"""list-campaigns.py — list campaigns discovered in ledger/campaigns/ (ticket #12 catalog).

Humans never run scripts (agents do); output is one line per campaign, `*` marks
the active one.

Usage:  python3 scripts/list-campaigns.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _ledger  # noqa: E402


def main() -> int:
    camps = _ledger.campaigns()
    if not camps:
        print("no campaigns yet — create one with the create-campaign skill")
        return 0
    active = _ledger.active_campaign()
    for slug, meta in camps:
        mark = "*" if slug == active else " "
        name = meta.get("name", slug)
        status = meta.get("status", "?")
        sessions = meta.get("session_count", 0)
        level = meta.get("starting_level", "?")
        print(f"{mark} {slug:<28} {status:<10} sessions={sessions:<3} start-level={level:<3} {name}")
    print(f"\n{len(camps)} campaign(s); active: {active}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
