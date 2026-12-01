#!/usr/bin/env python3
"""rules-lookup.py — shared SRD lookup over the vendored rules index (ticket #12 catalog).

Used by BOTH personas (DM for in-play rulings, sage for teaching). Resolves PHB
spell names through the alias map ("Bigby's Hand" -> "Arcane Hand"), then looks
up the exact name across the vendored SRD 5.1 tree and the SRD 5.2.1 backfill;
falls back to substring candidates. Paths are relative to rules/.

Usage:
  python3 scripts/rules-lookup.py "fireball"          # show best match + head of file
  python3 scripts/rules-lookup.py "Bigby's Hand"      # alias -> Arcane Hand
  python3 scripts/rules-lookup.py "acolyte" --list    # all candidates, paths only
  python3 scripts/rules-lookup.py "hex" --lines 40

Exit codes: 0 = found, 1 = not found.
"""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RULES = ROOT / "rules"
INDEX = RULES / "index"


def load_index():
    names = json.loads((INDEX / "names.json").read_text())
    aliases = json.loads((INDEX / "aliases.json").read_text())
    return names, aliases


def unobtainable():
    """PHB spells present in neither SRD 5.1 nor 5.2.1 — honest content gaps."""
    try:
        prov = json.loads((RULES / "PROVENANCE.json").read_text())
        return {s.lower() for s in prov["backfill_upstream"]["unobtainable_spells"]}
    except (OSError, KeyError):
        return set()


def resolve(query: str):
    """Return (resolved_name, [paths], note) or (None, [], note)."""
    names, aliases = load_index()
    aliases = {k.lower(): v for k, v in aliases.items()}
    q = query.strip().lower()
    note = None
    if q in aliases:
        note = f"alias: '{query.strip()}' is the PHB name for '{aliases[q]}' (SRD 5.1 de-branded)"
        q = aliases[q].lower()
    if q in names:
        return q, names[q], note
    hits = sorted(k for k in names if q in k)
    return None, hits, note


def snippet(path: Path, lines: int) -> str:
    text = path.read_text().splitlines()
    # skip markdown frontmatter if present
    if text and text[0].strip() == "---":
        try:
            end = next(i for i, l in enumerate(text[1:], 1) if l.strip() == "---")
            text = text[end + 1:]
        except StopIteration:
            pass
    return "\n".join(text[:lines])


def main() -> int:
    ap = argparse.ArgumentParser(description="look up a name in the vendored SRD index")
    ap.add_argument("name", help="rule element name (PHB spell names auto-alias)")
    ap.add_argument("--list", action="store_true", help="only list matching paths")
    ap.add_argument("--lines", type=int, default=25, help="preview lines (default 25)")
    args = ap.parse_args()

    if not INDEX.is_dir():
        print("index missing — regenerate with: python3 scripts/build-rules-index.py", file=sys.stderr)
        return 1

    name, paths, note = resolve(args.name)
    if note:
        print(note)
    if not name:
        if paths:
            print(f"no exact match for '{args.name}'; {len(paths)} candidates:")
            for p in paths[:20]:
                print(f"  {p}")
            if len(paths) > 20:
                print(f"  … and {len(paths) - 20} more")
            return 1
        if args.name.strip().lower() in unobtainable():
            print(f"not found: '{args.name}' — PHB spell absent from SRD 5.1 AND SRD 5.2.1 "
                  f"(unobtainable under any open license; content gap, see rules/NOTICE.md). "
                  f"Surface it in-product; candidates for original homebrew.")
            return 1
        print(f"not found: '{args.name}'")
        return 1

    for p in paths:
        target = RULES / p
        print(f"{p}" + ("  [SRD 5.2.1 backfill — 2024 mechanics]" if p.startswith("srd-5.2.1-backfill") else ""))
        if args.list:
            continue
        print("─" * 60)
        print(snippet(target, args.lines))
        print("─" * 60)
        break  # exact matches show one preview; --list for the rest
    if not args.list and len(paths) > 1:
        others = [p for p in paths if p != paths[0]]
        print(f"({len(paths) - 1} other match(es): {'; '.join(others)})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
