#!/usr/bin/env python3
"""validate-character.py — sanity-check a character sheet's frontmatter mechanics.

Per grill decision #7 the DM script-validates sheets after interviews; characters
are mutated only by scripts, so a valid sheet stays valid. Checks (2014 SRD 5.1
baseline, spell shortlist resolved through the rules-lookup index):

  FAIL  missing required frontmatter (name, race, class, level, abilities, hp)
  FAIL  ability scores outside 3–20; level outside 1–20; hp.current > hp.max
  WARN  stat method not recorded (decision #7: array / point-buy / 4d6dl must be recorded)
  WARN  race/class/background names do not resolve in the vendored SRD index
  FAIL  spell names (prepared/cantrips) do not resolve via rules-lookup (alias-aware)

Usage:  python3 scripts/validate-character.py <path/to/sheet.md> [more sheets...]
        python3 scripts/validate-character.py   # all sheets in the active campaign

Exit codes: 0 = all valid, 1 = at least one FAIL.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _ledger  # noqa: E402
import importlib.util  # noqa: E402

# the file is named with a hyphen (catalog name), so load it by path
_spec = importlib.util.spec_from_file_location("rules_lookup",
    Path(__file__).resolve().parent / "rules-lookup.py")
rl = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(rl)

REQUIRED = ["name", "race", "class", "level", "abilities", "hp"]
ABILITY_KEYS = ["str", "dex", "con", "int", "wis", "cha"]


def check(sheet: Path, meta) -> tuple[list, list]:
    fails, warns = [], []

    for f in REQUIRED:
        if f not in meta:
            fails.append(f"missing required field: {f}")
    if fails:
        return fails, warns

    abilities = meta["abilities"]
    if not isinstance(abilities, dict) or set(abilities) != set(ABILITY_KEYS):
        fails.append(f"abilities must be a map with exactly {ABILITY_KEYS}, got: {abilities}")
    else:
        bad = {k: v for k, v in abilities.items() if not (3 <= v <= 20)}
        if bad:
            fails.append(f"ability scores outside 3–20: {bad}")
    # stat method is required by decision #7 regardless of ability validity
    if not any(k in meta for k in ("abilities_method", "stat_method", "method")):
        warns.append("stat method not recorded (decision #7: array/point-buy/4d6dl) "
                     "— add abilities_method to the sheet")

    level = meta["level"]
    if not isinstance(level, int) or not (1 <= level <= 20):
        fails.append(f"level must be an integer 1–20, got: {level!r}")

    hp = meta["hp"]
    if isinstance(hp, dict):
        mx, cur = hp.get("max"), hp.get("current")
        if not isinstance(mx, int) or mx < 1:
            fails.append(f"hp.max must be a positive integer, got: {mx!r}")
        if isinstance(cur, int) and isinstance(mx, int) and cur > mx:
            fails.append(f"hp.current ({cur}) exceeds hp.max ({mx})")
    else:
        fails.append("hp must be a map with at least max/current")

    # names vs the vendored SRD index (warn only: naming is fuzzy, e.g. 'high elf')
    for field in ("race", "class", "background"):
        v = meta.get(field)
        if isinstance(v, str) and v:
            name, _, _ = rl.resolve(v)
            if name is None:
                cand, _, _ = rl.resolve(v.split()[-1])
                if cand is None:
                    warns.append(f"{field} '{v}' not found in the SRD index "
                                 f"(homebrew/gap content? surface it, don't hide it)")

    # spell shortlist resolution — hard requirement per decision #7 (DM-curated shortlists)
    spells = meta.get("spells")
    if isinstance(spells, dict):
        for group in ("prepared", "cantrips"):
            for sp in spells.get(group) or []:
                name, _, _ = rl.resolve(sp)
                if name is None:
                    fails.append(f"{group} spell '{sp}' does not resolve in the SRD index")
    return fails, warns


def main() -> int:
    args = sys.argv[1:]
    if args:
        pairs = []
        for a in args:
            p = Path(a)
            if not p.exists():
                print(f"error: no such sheet: {p}", file=sys.stderr)
                return 1
            meta, _ = _ledger.load(p)
            pairs.append((p, meta))
    else:
        camp = _ledger.active_campaign()
        pairs = _ledger.characters(camp)
        if not pairs:
            print(f"no character sheets in active campaign '{camp}'")
            return 1

    any_fail = False
    for path, meta in pairs:
        fails, warns = check(path, meta)
        name = meta.get("name", path.stem)
        if fails or warns:
            print(f"{path}  ({name})")
            for f in fails:
                print(f"  FAIL {f}")
            for w in warns:
                print(f"  WARN {w}")
        else:
            print(f"{path}  ({name})  OK")
        any_fail = any_fail or bool(fails)
    return 1 if any_fail else 0


if __name__ == "__main__":
    sys.exit(main())
