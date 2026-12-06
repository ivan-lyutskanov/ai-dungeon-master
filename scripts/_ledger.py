#!/usr/bin/env python3
"""_ledger.py — shared stdlib helpers for the ledger scripts. NOT a CLI tool.

The repo ships no yaml module dependency, so the ledger scripts share this tiny
frontmatter parser (a pragmatic subset: flat keys, nested indented maps, block
lists, inline {a: b} / [a, b] values, quoted strings, trailing comments).

Python 3 stdlib only. No install step.
"""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LEDGER = ROOT / "ledger"
RULES = ROOT / "rules"

_FRONTMATTER = re.compile(r"\A---[ \t]*\n(.*?)\n---[ \t]*\n?", re.S)


# --------------------------------------------------------------- tiny yaml subset

def _strip_comment(line: str) -> str:
    out, quote = [], None
    for i, ch in enumerate(line):
        if quote:
            out.append(ch)
            if ch == quote:
                quote = None
        elif ch in "\"'":
            quote = ch
            out.append(ch)
        elif ch == "#" and (i == 0 or line[i - 1] in " \t"):
            break
        else:
            out.append(ch)
    return "".join(out).rstrip()


def _scalar(s: str):
    s = s.strip()
    if len(s) >= 2 and s[0] == s[-1] and s[0] in "\"'":
        return s[1:-1]
    low = s.lower()
    if low in ("true", "yes"):
        return True
    if low in ("false", "no"):
        return False
    if low in ("null", "~", ""):
        return None
    try:
        return int(s)
    except ValueError:
        pass
    try:
        return float(s)
    except ValueError:
        pass
    return s


def _inline(s: str):
    """Parse an inline value: scalar, {a: b, c: [1,2]} or [a, 'b c', {d: 1}]."""
    s = s.strip()
    if not s:
        return None
    if s[0] == "{":
        if s[-1] != "}":
            raise ValueError(f"unbalanced braces in frontmatter value: {s}")
        out = {}
        for item in _split_items(s[1:-1]):
            if not item.strip():
                continue
            k, _, v = item.partition(":")
            out[_scalar(k)] = _inline(v) if v.lstrip()[:1] in "[{" else _scalar(v)
        return out
    if s[0] == "[":
        if s[-1] != "]":
            raise ValueError(f"unbalanced brackets in frontmatter value: {s}")
        return [_inline(item) for item in _split_items(s[1:-1])
                if item.strip()]
    return _scalar(s)


def _split_items(s: str):
    """Split an inline-collection body on top-level commas, honouring quotes/brackets.
    Apostrophes inside words (explorer's) are not treated as quotes."""
    items, buf, depth, quote = [], [], 0, None
    prev = ""
    for ch in s:
        if quote:
            buf.append(ch)
            if ch == quote and prev not in "\\" and ch in "\"":  # straight " closes
                quote = None
            prev = ch
            continue
        if ch == '"' and prev in " ([{,:":
            quote = ch
            buf.append(ch)
        elif ch in "[{":
            depth += 1
            buf.append(ch)
        elif ch in "]}":
            depth -= 1
            buf.append(ch)
        elif ch == "," and depth == 0:
            items.append("".join(buf))
            buf = []
        else:
            buf.append(ch)
        prev = ch
    items.append("".join(buf))
    return items


def parse_frontmatter(text: str):
    """Split a ledger markdown file into (meta dict, body str). Missing FM -> ({}, text)."""
    m = _FRONTMATTER.match(text)
    if not m:
        return {}, text
    lines = [_strip_comment(l) for l in m.group(1).splitlines()]

    def block(i: int, indent: int):
        d, current_key = {}, None
        while i < len(lines):
            line = lines[i]
            if not line.strip():
                i += 1
                continue
            cur = len(line) - len(line.lstrip(" "))
            s = line.lstrip()
            if cur < indent:
                break
            if s.startswith("- ") and current_key is not None:
                # block-list item for the pending key
                item = s[2:]
                d[current_key].append(_inline(item) if item.lstrip()[:1] in "[{" else _scalar(item))
                i += 1
                continue
            if cur > indent or (s.startswith("- ") and current_key is None):
                # stray deeper/orphan line — skip it so we always make progress
                i += 1
                continue
            # a key line at this indent
            k, _, v = line.partition(":")
            k, v = k.strip(), v.strip()
            if v:
                d[k] = _inline(v)
                current_key = None
                i += 1
                continue
            # key whose value lives on deeper lines: nested map or block list
            current_key = k
            i += 1
            j = i
            while j < len(lines) and not lines[j].strip():
                j += 1
            if j < len(lines):
                nxt = lines[j]
                ncur = len(nxt) - len(nxt.lstrip(" "))
                if ncur > indent:
                    if nxt.lstrip().startswith("- "):
                        d[k] = []          # items appended by the loop above
                    else:
                        sub, i = block(j, ncur)
                        d[k] = sub
                        current_key = None
            else:
                d[k] = None
        return d, i

    meta, _ = block(0, 0)
    return meta, text[m.end():]


def load(path: Path):
    return parse_frontmatter(path.read_text())


# --------------------------------------------------------------- ledger discovery

def active_campaign() -> str:
    text = (LEDGER / "LEDGER.md").read_text()
    m = re.search(r"^active_campaign:\s*(\S+)", text, re.M)
    if not m:
        raise SystemExit("error: ledger/LEDGER.md has no active_campaign")
    return m.group(1)


def current_session(camp: str) -> int:
    """Current session number from state/session.md frontmatter (default 1)."""
    p = LEDGER / "campaigns" / camp / "state" / "session.md"
    if p.exists():
        m = re.search(r"^session:\s*(\d+)", p.read_text(), re.M)
        if m:
            return int(m.group(1))
    return 1


def rolls_path(camp: str) -> Path:
    """Append-only dice log for one campaign (state/rolls.jsonl)."""
    return LEDGER / "campaigns" / camp / "state" / "rolls.jsonl"


def campaigns():
    """[(slug, meta), ...] discovered by directory scan — no duplicate index."""
    out = []
    base = LEDGER / "campaigns"
    if not base.is_dir():
        return out
    for d in sorted(base.iterdir()):
        f = d / "campaign.md"
        if d.is_dir() and f.exists():
            meta, _ = load(f)
            out.append((d.name, meta))
    return out


def characters(camp: str):
    """[(path, meta), ...] for one campaign's sheets."""
    d = LEDGER / "campaigns" / camp / "characters"
    if not d.is_dir():
        return []
    out = []
    for f in sorted(d.glob("*.md")):
        meta, _ = load(f)
        out.append((f, meta))
    return out
