#!/usr/bin/env python3
"""switch-campaign.py — rewrite the active_campaign pointer in ledger/LEDGER.md.

Per the ledger schema this is the ONLY global mutable state; discovery of the
list itself is a directory scan (no index to drift).

Usage:  python3 scripts/switch-campaign.py <campaign-slug>
"""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _ledger  # noqa: E402


def main() -> int:
    if len(sys.argv) != 2:
        print("usage: switch-campaign.py <campaign-slug>", file=sys.stderr)
        return 1
    slug = sys.argv[1]
    known = {s for s, _ in _ledger.campaigns()}
    if slug not in known:
        print(f"error: no campaign '{slug}' — run scripts/list-campaigns.py", file=sys.stderr)
        return 1

    pointer = _ledger.LEDGER / "LEDGER.md"
    text = pointer.read_text()
    old = _ledger.active_campaign()
    new_text, n = re.subn(r"^active_campaign:\s*\S+", f"active_campaign: {slug}", text, count=1, flags=re.M)
    if n != 1:
        print("error: no active_campaign line in LEDGER.md to rewrite", file=sys.stderr)
        return 1
    pointer.write_text(new_text)
    if old == slug:
        print(f"active campaign already {slug} (pointer rewritten, no change)")
    else:
        print(f"active campaign: {old} -> {slug}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
