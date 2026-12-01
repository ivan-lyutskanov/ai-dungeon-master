#!/usr/bin/env python3
"""build-rules-index.py — regenerate rules/manifest.json and rules/index/ from the vendored trees.

Committed generator for the GENERATED index files (so the index is reproducible
without remembering the incantation). Run after re-vendoring or whenever the
rules trees change:

    python3 scripts/build-rules-index.py

Python 3 stdlib only. No install step.
"""
import json
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RULES = ROOT / "rules"

# PHB spell name -> de-branded SRD 5.1 name (docs/research/srd-5.1-sourcing.md §6).
# Used so player-facing lookups under PHB names still resolve.
SPELL_ALIASES = {
    "Bigby's Hand": "Arcane Hand",
    "Mordenkainen's Sword": "Arcane Sword",
    "Nystul's Magic Aura": "Arcanist's Magic Aura",
    "Tasha's Hideous Laughter": "Hideous Laughter",
    "Evard's Black Tentacles": "Black Tentacles",
    "Drawmij's Instant Summons": "Instant Summons",
    "Leomund's Secret Chest": "Secret Chest",
    "Leomund's Tiny Hut": "Tiny Hut",
    "Melf's Acid Arrow": "Acid Arrow",
    "Mordenkainen's Faithful Hound": "Faithful Hound",
    "Mordenkainen's Magnificent Mansion": "Magnificent Mansion",
    "Mordenkainen's Private Sanctum": "Private Sanctum",
    "Otiluke's Freezing Sphere": "Freezing Sphere",
    "Otiluke's Resilient Sphere": "Resilient Sphere",
    "Otto's Irresistible Dance": "Irresistible Dance",
    "Rary's Telepathic Bond": "Telepathic Bond",
    "Tenser's Floating Disk": "Floating Disk",
}

# name collisions inside the 5.1 tree, keyed by stem -> list of (subtree path, label)
# pairs; the label becomes "Name (label)" in the index so both are addressable.
DISAMBIGUATE = {
    "Acolyte": [("Backgrounds", "background"), ("Monsters", "monster")],
    "Druid": [("Classes", "class"), ("Monsters", "monster")],
    "Sphere of Annihilation": [("Magic Items", "magic item"), ("Traps", "trap")],
}


def key(name: str) -> str:
    return name.lower()


def main() -> int:
    if not (RULES / "srd-5.1").is_dir():
        print("error: rules/srd-5.1/ missing — vendor it first (see rules/README.md)", file=sys.stderr)
        return 1

    names: dict[str, list[dict]] = defaultdict(list)
    sections: dict[str, list[str]] = defaultdict(list)

    for tree in ("srd-5.1", "srd-5.2.1-backfill"):
        base = RULES / tree
        if not base.is_dir():
            continue
        for path in sorted(base.rglob("*.md")):
            if "_upstream" in path.parts:
                continue  # pristine copy is for diffing, not lookup
            rel = path.relative_to(RULES).as_posix()
            stem = path.stem
            # collision disambiguation: "Acolyte (background)", "Acolyte (monster)"
            for prefix, label in DISAMBIGUATE.get(stem, []):
                if rel.startswith(f"{tree}/{prefix}/"):
                    names[key(f"{stem} ({label})")].append(rel)
            names[key(stem)].append(rel)
            sections[tree].append(rel)

    aliases = dict(SPELL_ALIASES)
    unresolved = [t for t in aliases.values() if key(t) not in names]
    if unresolved:
        print(f"warning: alias targets not found in the tree: {', '.join(sorted(unresolved))}", file=sys.stderr)

    index_dir = RULES / "index"
    index_dir.mkdir(exist_ok=True)

    out_names = {n: sorted(paths) for n, paths in sorted(names.items())}
    (index_dir / "names.json").write_text(json.dumps(out_names, indent=2, sort_keys=True) + "\n")
    (index_dir / "aliases.json").write_text(json.dumps(aliases, indent=2, sort_keys=True) + "\n")

    manifest = {
        "_generated": "DO NOT EDIT — regenerate with scripts/build-rules-index.py",
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "provenance": "PROVENANCE.json",
        "attribution": "NOTICE.md",
        "trees": {
            tree: {
                "files": len(files),
                "attribution": ("SRD 5.1, Wizards of the Coast, CC-BY-4.0 — see NOTICE.md"
                                if tree == "srd-5.1" else
                                "SRD 5.2.1, Wizards of the Coast, CC-BY-4.0 — separate attribution, see NOTICE.md"),
            }
            for tree, files in sorted(sections.items())
        },
        "aliases": len(aliases),
    }
    (RULES / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")

    total = sum(len(p) for p in names.values())
    print(f"indexed {len(sections.get('srd-5.1', []))} srd-5.1 files, "
          f"{len(sections.get('srd-5.2.1-backfill', []))} backfill files "
          f"({total} index entries incl. aliases), {len(aliases)} PHB->SRD aliases")
    return 0


if __name__ == "__main__":
    sys.exit(main())
