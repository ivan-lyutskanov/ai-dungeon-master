#!/usr/bin/env python3
"""dice.py — dice for the table (wayfinder ticket #5; catalog script, #12).

Command surface + log format that keeps honor-system dice logging frictionless
at the table. All rolls append to the active campaign's `state/rolls.jsonl`.

Usage:
  python3 scripts/dice.py roll  "1d20+5" --adv --who thorn --what "attack: warhammer" --context "vs sahuagin A"
  python3 scripts/dice.py log   "1d20+5" 14 --who thorn --what "attack: warhammer"     # physical: 14 = die face
  python3 scripts/dice.py log   14                              # shortcut: reuses last expr + who
  python3 scripts/dice.py log   "4d6" 5,3,6,2 --who dm --what "bandit damage"
  python3 scripts/dice.py stats --who elena            # 6x 4d6-drop-lowest (character creation)
  python3 scripts/dice.py last -n 5                    # show recent rolls from the ledger

Python 3 stdlib only. No install step.
"""
import argparse, json, random, re, sys, time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _ledger  # noqa: E402

ROOT = _ledger.ROOT
LEDGER = _ledger.LEDGER
active_campaign = _ledger.active_campaign
rolls_path = _ledger.rolls_path
current_session = _ledger.current_session

# ---------------------------------------------------------------- expressions

DIE = re.compile(r"(\d*)d(\d+)(?:(kh|kl|dl)(\d*))?", re.I)
CONST = re.compile(r"([+-])\s*(\d+)")
TOKEN = re.compile(r"([+-]?)\s*(\d*d\d+(?:[a-z]{2}\d*)?|\d+)", re.I)


def parse(expr):
    """Parse '2d20kh+5' -> [(sign, kind, spec)] where kind is die|const."""
    s = expr.replace(" ", "").lower()
    if not s:
        raise ValueError("empty expression")
    terms, pos = [], 0
    while pos < len(s):
        m = TOKEN.match(s, pos)
        if not m:
            raise ValueError(f"cannot parse at '{s[pos:]}' in {expr!r}")
        sign = -1 if m.group(1) == "-" else 1
        tok = m.group(2)
        dm = DIE.fullmatch(tok)
        if dm:
            n = int(dm.group(1) or 1)
            sides = int(dm.group(2))
            mode, keep = dm.group(3), int(dm.group(4) or 1)
            if not (1 <= n <= 100 and 2 <= sides <= 1000):
                raise ValueError(f"implausible die {tok}")
            terms.append((sign, "die", (n, sides, mode, keep)))
        else:
            terms.append((sign, "const", int(tok)))
        pos = m.end()
    return terms


def roll_expr(expr, rng):
    """Roll an expression. Returns (faces_per_term, total)."""
    total = 0
    rolled = []  # per die-term: list of face values actually kept, plus dropped
    for sign, kind, spec in parse(expr):
        if kind == "const":
            total += sign * spec
            continue
        n, sides, mode, keep = spec
        faces = sorted((rng.randint(1, sides) for _ in range(n)), reverse=True)
        if mode in ("kh", "k"):          # keep highest N (advantage = 2d20kh)
            kept, dropped = faces[:keep], faces[keep:]
        elif mode == "kl":               # keep lowest N (disadvantage)
            kept, dropped = faces[n - keep:], faces[:n - keep]
        elif mode == "dl":               # drop lowest N (4d6dl)
            dropped = faces[n - keep:] if keep < n else []
            kept = faces[: n - keep] if keep < n else faces
        else:
            kept, dropped = faces, []
        total += sign * sum(kept)
        rolled.append({"expr": tok_str(spec), "kept": kept, "dropped": dropped})
    return rolled, total


def tok_str(spec):
    n, sides, mode, keep = spec
    return f"{n}d{sides}" + (f"{mode}{keep if keep != 1 or mode == 'dl' else ''}" if mode else "")


def split_faces(expr):
    """How many die-face values a physical report needs for this expr."""
    return sum(spec[0] for sign, kind, spec in parse(expr) if kind == "die")


# ---------------------------------------------------------------- ledger glue

def append(entry):
    path = rolls_path(active_campaign())
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a") as f:
        f.write(json.dumps(entry) + "\n")


D20 = re.compile(r"\d*d20(?:k[hl]\d*)?", re.I)


def is_crit(rolled):
    """Nat 20 = a 20 kept on a d20 term; nat 1 = every kept face is a 1."""
    for term in rolled:
        if not D20.fullmatch(term["expr"]):
            continue
        if 20 in term["kept"]:
            return "nat 20"
        if term["kept"] and all(f == 1 for f in term["kept"]):
            return "nat 1"
    return None


def fmt(rolled, total):
    parts = []
    for t in rolled:
        s = f"{t['expr']}=[{', '.join(map(str, t['kept']))}]"
        if t["dropped"]:
            s += f" (dropped {t['dropped']})"
        parts.append(s)
    flag = is_crit(rolled)
    crit = f"  *** {flag.upper()} ***" if flag == "nat 20" else (f"  (nat 1)" if flag else "")
    return "  ".join(parts) + f"  =>  {total}{crit}"


# ---------------------------------------------------------------- commands

def base_entry(args, mode, expr, rolled, total, extra=None):
    e = {
        "ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "session": args.session or current_session(active_campaign()),
        "who": args.who or "dm",
        "what": args.what or "",
        "mode": mode,
        "expr": expr,
        "rolls": [f for t in rolled for f in t["kept"]],
        "total": total,
        "context": args.context or "",
    }
    if extra:
        e.update(extra)
    return e


def cmd_roll(args):
    if args.adv and args.dis:
        sys.exit("error: --adv and --dis are mutually exclusive")
    rng = random.Random(args.seed) if args.seed else random.SystemRandom()
    # advantage/disadvantage rewrites every d20 term: 1d20 -> 2d20kh / 2d20kl
    if args.adv:
        args.expr = re.sub(r"(\d*)d20", r"2d20kh", args.expr, flags=re.I)
    if args.dis:
        args.expr = re.sub(r"(\d*)d20", r"2d20kl", args.expr, flags=re.I)
    rolled, total = roll_expr(args.expr, rng)
    print(fmt(rolled, total))
    if args.dry:
        print("(dry run — not logged)")
        return
    e = base_entry(args, "digital", args.expr, rolled, total)
    append(e)
    print(f"logged -> {rolls_path(active_campaign()).relative_to(ROOT)}")


def last_entry():
    """Last roll in the ledger — source of truth for the sticky shortcut."""
    path = rolls_path(active_campaign())
    if not path.exists():
        sys.exit("error: no rolls logged yet — give the expression, e.g. log \"1d20+5\" 14")
    lines = path.read_text().strip().splitlines()
    if not lines:
        sys.exit("error: no rolls logged yet — give the expression, e.g. log \"1d20+5\" 14")
    try:
        return json.loads(lines[-1])
    except json.JSONDecodeError as e:
        sys.exit(f"error: corrupt last line in {path.relative_to(ROOT)}: {e}")


FACES = re.compile(r"^\d+(?:,\d+)*$")


def cmd_log(args):
    # one positional: if it's digits/commas it's reported faces (sticky expr);
    # otherwise it's the expression and faces are required
    if args.faces is None:
        if FACES.fullmatch(args.value):
            args.faces, args.value = args.value, None
        else:
            sys.exit("error: report the die face(s), e.g. log \"1d20+5\" 14 or just: log 14")
    sticky = last_entry() if args.value is None else None
    if sticky is not None:
        args.value = sticky["expr"]
        if args.who is None:
            args.who = sticky["who"]
        print(f"(reusing {args.value!r} for {args.who})")
    args.expr = args.value
    rolled, total = roll_expr(args.expr, random.SystemRandom())
    faces = [int(x) for x in args.faces.replace(" ", "").split(",")]
    need = split_faces(args.expr)
    if len(faces) != need:
        sys.exit(f"error: {args.expr!r} needs {need} die face(s) reported, got {len(faces)} — e.g. comma-separated for multiple dice")
    # rebuild total from REPORTED faces, ignoring the digital roll we just made
    total = 0
    rebuilt, i = [], 0
    for sign, kind, spec in parse(args.expr):
        if kind == "const":
            total += sign * spec
            continue
        n, sides, mode, keep = spec
        chunk = sorted(faces[i : i + n], reverse=True)
        i += n
        if mode in ("kh", "k"):
            kept = chunk[:keep]
        elif mode == "kl":
            kept = chunk[n - keep :]
        elif mode == "dl":
            kept = chunk[: n - keep]
        else:
            kept = chunk
        total += sign * sum(kept)
        rebuilt.append({"expr": tok_str(spec), "kept": kept, "dropped": [f for f in chunk if f not in kept]})
    print(fmt(rebuilt, total))
    if args.dry:
        print("(dry run — not logged)")
        return
    e = base_entry(args, "physical", args.expr, rebuilt, total)
    e["rolls"] = faces  # honor system: log exactly what was reported
    append(e)
    print(f"logged -> {rolls_path(active_campaign()).relative_to(ROOT)}")


def cmd_stats(args):
    rng = random.Random(args.seed) if args.seed else random.SystemRandom()
    out = []
    for i in range(6):
        rolled, total = roll_expr("4d6dl", rng)
        out.append((i + 1, rolled[0], total))
    for n, t, total in out:
        print(f"stat {n}: 4d6dl {t['kept']} (dropped {t['dropped']}) = {total}")
    print(f"array: [{', '.join(str(t) for _, _, t in out)}]")
    if not args.dry:
        e = base_entry(args, "digital", "6x4d6dl", [{"expr": "6x4d6dl", "kept": [t for _, _, t in out], "dropped": []}], sum(t for _, _, t in out))
        append(e)
        print(f"logged -> {rolls_path(active_campaign()).relative_to(ROOT)}")


def cmd_last(args):
    path = rolls_path(active_campaign())
    if not path.exists():
        sys.exit("error: no rolls logged yet")
    lines = path.read_text().strip().splitlines()[- args.n :]
    for line in lines:
        try:
            r = json.loads(line)
        except json.JSONDecodeError as e:
            sys.exit(f"error: corrupt line in {path.relative_to(ROOT)}: {e}")
        print(f"[{r['ts']}] s{r['session']} {r['who']:20s} {r['what'][:40]:40s} {r['mode']:8s} {r['expr']} = {r['total']}")


def main():
    ap = argparse.ArgumentParser(description="table dice CLI (tickets #5, #12)")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("roll", help="digital roll, logged")
    p.add_argument("expr"); p.add_argument("--adv", action="store_true"); p.add_argument("--dis", action="store_true")
    p.add_argument("--who"); p.add_argument("--what"); p.add_argument("--context")
    p.add_argument("--seed", type=int); p.add_argument("--session", type=int); p.add_argument("--dry", action="store_true")
    p.set_defaults(func=cmd_roll)

    p = sub.add_parser("log", help="report physical die faces, logged; `log 14` reuses last expr + who")
    p.add_argument("value"); p.add_argument("faces", nargs="?", default=None)
    p.add_argument("--who"); p.add_argument("--what"); p.add_argument("--context")
    p.add_argument("--session", type=int); p.add_argument("--dry", action="store_true")
    p.set_defaults(func=cmd_log)

    p = sub.add_parser("stats", help="6x 4d6-drop-lowest array")
    p.add_argument("--who"); p.add_argument("--what"); p.add_argument("--context"); p.add_argument("--seed", type=int); p.add_argument("--session", type=int); p.add_argument("--dry", action="store_true")
    p.set_defaults(func=cmd_stats)

    p = sub.add_parser("last", help="show recent rolls")
    p.add_argument("-n", type=int, default=5)
    p.set_defaults(func=cmd_last)

    args = ap.parse_args()
    try:
        args.func(args)
    except ValueError as e:  # bad dice expressions -> clean message, no traceback
        sys.exit(f"error: {e}")


if __name__ == "__main__":
    main()
