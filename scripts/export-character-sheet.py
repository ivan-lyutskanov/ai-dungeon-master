#!/usr/bin/env python3
"""export-character-sheet.py — player-facing PDF character sheet (#19).

Renders a character's ledger data as an A4 portrait PDF the host can send to
friends. DM-facing sections are never rendered — the only prose sections
included are Appearance and Personality & bonds; anything else in the body
(e.g. "Notes for the DM") stays in the ledger. Dead/retired characters export
fine: status is shown on the sheet.

Layout mirrors the official 5e character sheet (WotC fillable form) — host
request 2026-12-06:

- **Page 1** — header (name + class/level, background, player, race,
  alignment, XP boxes), then three columns:
  left: ability score/modifier blocks, inspiration/proficiency, saving
  throws (proficiency dotted), the full skill list with computed modifiers,
  passive perception, languages;
  middle: AC/initiative/speed, HP (with temp), hit dice + death saves,
  attacks table, equipment & coin;
  right: Appearance, Personality & bonds (player-facing prose), and the
  features & traits name list.
- **Spellcasting page** (casters) — spellcasting class/level/ability boxes,
  spell save DC + attack bonus (parsed from the sheet's spellcasting feature
  or the `spells:` dict), slot boxes, then the cantrip/spell table in the
  official columns (name | casting time | range | components | duration)
  with a compact description line under each entry.
- **Details pages** — every feature and ability with its full SRD rule text,
  resolved AT RUN TIME from the vendored SRD (`rules/index/`, same resolution
  as rules-lookup.py, PHB aliases included; class/background/race files for
  features). No WotC text is hardcoded in this script — it reads `rules/`
  live, so a re-vendor updates the sheets. Anything not found in the vendored
  SRD renders as the raw sheet text plus an explicit "(not in the vendored
  SRD — homebrew/table content)" note: gaps surface, never silently
  disappear. Accepts both sheet spell shapes: the `spells:` dict
  (dc/attack/slots/cantrips/spells...) and flat `cantrips:` /
  `spells_prepared:` keys.
- **Precision — derived, never invented** — a sheet's `features:` list is
  routinely sparser than what the character actually has, so the exporter
  derives the rest from the vendored SRD at export time: class features from
  the class table at the character's level, the chosen subclass's
  (domain/archetype) features with their level gates, racial traits, and the
  background feature. The spellcasting page derives slots / save DC / attack
  bonus from the class table and ability scores when the sheet doesn't
  record them, adds subclass always-prepared spells (e.g. domain spells) and
  feature-granted cantrips to the spell tables, and knows every SRD caster
  class. Recorded values always win over derived duplicates; what can't be
  derived (a player's unrecorded spell choice) is printed as a warning on
  stderr instead of silently missing from the sheet.

SRD-cited text stays inside the generated PDF (a gitignored derived
artifact) — this script copies nothing into the repo.

Optional feature: needs fpdf2 in .venv/ (bootstrap with the /setup skill,
requirements registry id `pdf-character-sheets`). The game is fully playable
without it. Run with the project venv python:  .venv/bin/python scripts/...

Usage:  <venv-python> scripts/export-character-sheet.py <character-slug> [campaign-slug]
        (.venv/bin/python on Linux/macOS, .venv/Scripts/python on Windows)

Output: ledger/campaigns/<campaign>/exports/<character-slug>.pdf (overwritten
on re-export; gitignored derived snapshot). Saved locally only — delivery is
the host's business.

Exit codes: 0 = PDF written; 1 = error.
"""
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _ledger  # noqa: E402

try:
    from fpdf import FPDF
except ImportError:
    FPDF = None

ROOT = _ledger.ROOT
RULES = ROOT / "rules"
INDEX = RULES / "index"
ABILITY_KEYS = ["str", "dex", "con", "int", "wis", "cha"]
ABILITY_TITLES = {"str": "Strength (STR)", "dex": "Dexterity (DEX)",
                  "con": "Constitution (CON)", "int": "Intelligence (INT)",
                  "wis": "Wisdom (WIS)", "cha": "Charisma (CHA)"}
PROSE_SECTIONS = ("appearance", "personality & bonds")
PAGE_H, PAGE_W, MARGIN = 297.0, 210.0, 10.0
USABLE_W = PAGE_W - 2 * MARGIN          # 190mm
BOTTOM = PAGE_H - MARGIN                # lowest drawable y (287)
COL_GAP = 3.0
COL_W = (USABLE_W - 2 * COL_GAP) / 3    # 3-column official layout
TINY, SMALL, BODY = 6.5, 7.5, 9
DETAIL_SIZE = 8.5
DETAIL_H = 3.8

SKILLS = [  # (display name, ability key) — the full SRD skill list, official order
    ("Acrobatics", "dex"), ("Animal Handling", "wis"), ("Arcana", "int"),
    ("Athletics", "str"), ("Deception", "cha"), ("History", "int"),
    ("Insight", "wis"), ("Intimidation", "cha"), ("Investigation", "int"),
    ("Medicine", "wis"), ("Nature", "int"), ("Perception", "wis"),
    ("Performance", "cha"), ("Persuasion", "cha"), ("Religion", "int"),
    ("Sleight of Hand", "dex"), ("Stealth", "dex"), ("Survival", "wis"),
]
SPELL_ABILITY_BY_CLASS = {"cleric": "Wis", "druid": "Wis", "wizard": "Int",
                          "sorcerer": "Cha", "bard": "Cha", "warlock": "Cha",
                          "paladin": "Cha", "ranger": "Wis"}
# Sheet-word -> SRD-heading variants (e.g. sheet says "elven", SRD says "Elf").
FEATURE_VARIANTS = {"elven weapon training": "elf weapon training"}
ORDINAL_RE = re.compile(r"^(\d+)(?:st|nd|rd|th)$")
LEVEL_MARKER_RE = re.compile(r"(\d+)(?:st|nd|rd|th)[ -]level", re.I)
# Racial trait bullets that carry no new mechanic for the traits list: they
# are already shown on page 1 (scores, speed, languages) or are pure flavor.
DESCRIPTIVE_TRAITS = {"ability score increase", "age", "alignment", "size",
                      "speed", "languages"}


class RulesLookupError(Exception):
    """Rules index missing/corrupt — details degrade to sheet text, never crash."""


# --------------------------------------------------------------- rules index

def _norm(s: str) -> str:
    """Lowercase, collapse everything non-alphanumeric to single spaces."""
    return re.sub(r"[^a-z0-9]+", " ", s.lower()).strip()


def load_rules_index() -> dict:
    """{normalized name: [relative paths]} from rules/index/names.json, with
    PHB aliases folded in (alias -> SRD name). Raises RulesLookupError if the
    index is missing (re-vendor with scripts/build-rules-index.py)."""
    try:
        names = json.loads((INDEX / "names.json").read_text())
        aliases = json.loads((INDEX / "aliases.json").read_text())
    except (OSError, ValueError) as exc:
        raise RulesLookupError(f"rules index unreadable ({exc}) — run "
                               "scripts/build-rules-index.py; details degrade "
                               "to sheet text") from None
    table = {}
    for name, paths in names.items():
        table.setdefault(_norm(name), []).extend(paths)
    for alias, target in aliases.items():
        table.setdefault(_norm(alias), []).extend(table.get(_norm(target), []))
    return table


def resolve_spell(index: dict, name: str):
    """(display_name, abs_path) for one spell name, or None. Prefers the
    /Spells/ paths so e.g. 'light' doesn't resolve to a monster or item."""
    for path in index.get(_norm(name), []):
        if "/Spells/" in path:
            return str(name).title(), RULES / path
    return None


def parse_spell_file(path: Path) -> dict:
    """{name, level_line, meta: [(label, value)], description} from one vendored
    spell file: '# Name', an italic level/school line, '**Label:** value'
    bullets, then the description paragraphs."""
    lines = path.read_text().splitlines()
    name, level_line, meta, desc = "?", "", [], []
    seen_meta = False
    for raw in lines:
        line = raw.strip()
        if not line:
            if desc and desc[-1] != "":
                desc.append("")
            continue
        if line.startswith("# "):
            name = line[2:].strip()
        elif re.match(r"^_\*\*?.+?\*\*_?$|^_.+_$", line) and not meta:
            level_line = line.strip("_*")
        elif line.startswith("- **"):
            m = re.match(r"^-\s*\*\*(.+?):\*\*\s*(.*)$", line)
            if m:
                meta.append((m.group(1), m.group(2)))
                seen_meta = True
        elif seen_meta and not line.startswith("#"):
            desc.append(line)
    return {"name": name or path.stem, "level_line": level_line,
            "meta": meta, "description": "\n".join(desc).strip()}


def spell_meta_dict(spell: dict) -> dict:
    """{casting time, range, components, duration} values from a parsed spell."""
    out = {}
    for label, value in spell["meta"]:
        key = _norm(label).replace(" ", "_")
        if key in ("casting_time", "range", "components", "duration"):
            out[key] = value
    return out


# --------------------------------------------------------------- feature detail

def _capital(word: str) -> str:
    return "-".join(p.capitalize() for p in word.split("-"))


def _source_paths(meta: dict) -> list:
    """Vendored files most likely to hold this character's features: class,
    background (homebrew suffix stripped), race (full/word candidates)."""
    out = []
    klass = str(meta.get("class", "")).strip()
    if klass:
        out.append(RULES / "srd-5.1" / "Classes" / _capital(klass) / f"{_capital(klass)}.md")
    bg = str(meta.get("background", "")).strip()
    bg = re.sub(r"\s*\(.*?\)\s*$", "", bg).strip()  # drop "(homebrew)" etc.
    if bg:
        out.append(RULES / "srd-5.1" / "Backgrounds" / f"{_capital(bg)}.md")
    race = str(meta.get("race", "")).strip()
    words = [w for w in re.split(r"[\s-]+", race) if w]
    for cand in [race, *reversed(words)]:
        if cand:
            out.append(RULES / "srd-5.1" / "Races" / f"{_capital(cand)}.md")
    seen, uniq = set(), []
    for p in out:
        if p.is_file() and p not in seen:
            seen.add(p)
            uniq.append(p)
    return uniq


def _section_body(text: str, heading_norm: str):
    """Body of the first '#..#' heading whose normalized text matches (exact
    first, then suffix), until the next heading of the same or higher level —
    deeper subsections are included, so a feature renders its full rule text
    (e.g. Spellcasting including its Cantrips/Prepare subsections). Background
    '## Feature: X' headings match by X. Returns None when no heading matches."""
    lines = text.splitlines()
    target = _norm(heading_norm)
    exact = suffix = None
    for i, line in enumerate(lines):
        m = re.match(r"^(#{2,4})\s+(?:Feature:\s*)?(.+?)\s*$", line)
        if not m:
            continue
        depth = len(m.group(1))
        head = _norm(m.group(2))
        if head == target and exact is None:
            exact = (i, depth)
        elif suffix is None and (head.endswith(target) or target.endswith(head)):
            suffix = (i, depth)
    start = exact if exact is not None else suffix
    if start is None:
        return None
    body = []
    for line in lines[start[0] + 1:]:
        m = re.match(r"^(#{2,6})\s", line)
        if m and len(m.group(1)) <= start[1]:
            break
        if line.strip():
            body.append(line.strip())
    return "\n\n".join(body).strip() or None


def _race_trait(text: str, target_norm: str):
    """'_**Fey Ancestry.**_ rest of paragraph' inline trait match (race files)."""
    for line in text.splitlines():
        m = re.match(r"^_\*\*(.+?)\.\*\*_\s*(.*)$", line.strip())
        if m and _norm(m.group(1)) == target_norm:
            body = m.group(2).strip()
            return f"{m.group(1)}: {body}" if body else m.group(1)
    return None


def feature_detail(feature: str, meta: dict, index: dict):
    """(label, detail, source_note) for one frontmatter feature string, or
    (label, None, note) when the vendored SRD doesn't carry it — the gap is
    surfaced, never hidden. Reads rules/ live; nothing is hardcoded."""
    m = re.match(r"^(.*?)\s*\((.*)\)\s*$", feature.strip())
    base, note = (m.group(1).strip(), m.group(2).strip()) if m else (feature.strip(), None)
    label = f"{base} ({note})" if note else base
    low = base.lower()

    # "high elf cantrip: light" — the trailing name IS a spell; resolve it.
    if "cantrip" in low and ":" in low:
        spell_name = base.split(":", 1)[1].strip()
        hit = resolve_spell(index, spell_name)
        if hit:
            return label, _format_spell(parse_spell_file(hit[1])), "SRD spell"
    target = low.split(":")[-1].strip()          # "fighting style: dueling" -> dueling
    target = FEATURE_VARIANTS.get(target, target)
    tnorm = _norm(target)
    if not tnorm:
        return label, None, "not in the vendored SRD — homebrew/table content"

    for path in _source_paths(meta):
        text = path.read_text()
        rel = path.relative_to(RULES / "srd-5.1")
        detail = _section_body(text, target) or _race_trait(text, tnorm)
        if detail:
            return label, detail, f"SRD: {rel}"
    return label, None, "not in the vendored SRD — homebrew/table content"


def _format_spell(spell: dict) -> str:
    """One parsed spell file -> the detail text rendered under its name."""
    parts = []
    if spell["level_line"]:
        parts.append(spell["level_line"])
    if spell["meta"]:
        parts.append(" · ".join(f"{k}: {v}" for k, v in spell["meta"]))
    if spell["description"]:
        parts.append(spell["description"])
    return "\n\n".join(parts)


# --------------------------------------------------------------- srd derivation
# The sheet's features/spells lists are hand-curated and routinely sparser
# than what the character actually has; everything below derives the rest from
# the vendored SRD at export time. Derived data is marked, recorded data wins,
# and what cannot be derived is reported — never silently missing.

def _table_cells(line: str) -> list:
    return [c.strip() for c in line.strip().strip("|").split("|")]

def parse_class_table(text: str):
    """(header, rows) of the class progression table (the one with Level and
    Features columns); rows are cell lists. ([], []) when not found."""
    lines = text.splitlines()
    for i, line in enumerate(lines):
        if line.startswith("|") and "Level" in line and "Features" in line:
            rows = []
            for raw in lines[i + 2:]:
                if not raw.startswith("|"):
                    break
                rows.append(_table_cells(raw))
            return _table_cells(line), rows
    return [], []

def _row_at_level(rows: list, level: int):
    for cells in rows:
        if cells and ORDINAL_RE.match(cells[0]) and int(ORDINAL_RE.match(cells[0]).group(1)) == level:
            return cells
    return None

def class_progression(meta: dict):
    """The class table row at the sheet's level: {'class', 'level', 'features',
    'cantrips_known', 'slots'}. Handles every vendored table shape (monk/rogue
    carry extra columns before Features; warlock keys its single pact-magic
    slot column by the Slot Level column). None when the class file or table
    is unreadable — callers degrade to recorded data only."""
    klass = str(meta.get("class", "")).strip()
    try:
        level = int(meta.get("level"))
    except (TypeError, ValueError):
        return None
    if not klass or not 1 <= level <= 20:
        return None
    path = RULES / "srd-5.1" / "Classes" / _capital(klass) / f"{_capital(klass)}.md"
    if not path.is_file():
        return None
    header, rows = parse_class_table(path.read_text())
    cells = _row_at_level(rows, level) if header else None
    if cells is None:
        return None
    out = {"class": klass, "level": level, "features": [],
           "cantrips_known": None, "slots": {}}
    def col(pattern):
        for i, h in enumerate(header):
            if re.match(pattern, h, re.I):
                return i
        return None
    # features accumulate over levels 1..level (deduped: later variants like
    # 'Action Surge (two uses)' don't re-list the level-2 grant)
    fi = col(r"Features\s*$")
    if fi is not None:
        seen = set()
        for lvl in range(1, level + 1):
            cells = _row_at_level(rows, lvl)
            if cells is None or fi >= len(cells):
                continue
            for f in (x.strip() for x in cells[fi].split(",")):
                if not f or f == "—":
                    continue
                core = _core_norms(f)
                if core and not (core & seen):
                    seen |= core
                    out["features"].append(f)
    cells = _row_at_level(rows, level)
    ci = col(r"Cantrips Known\s*$")
    if ci is not None and cells and ci < len(cells) and re.match(r"^\d+$", cells[ci]):
        out["cantrips_known"] = int(cells[ci])
    # spell-slot columns: 'Spell Slots — 1st' starts a run, bare '2nd'..'9th'
    # headers continue it; a level-less 'Spell Slots' (warlock) is keyed by
    # the separate 'Slot Level' column in the same row.
    slot_cols, nxt = [], None
    for i, h in enumerate(header):
        if "spell slot" in h.lower():
            m = re.search(r"(\d+)(?:st|nd|rd|th)", h)
            nxt = int(m.group(1)) if m else None
            slot_cols.append((i, nxt))
        elif slot_cols and ORDINAL_RE.match(h):
            nxt = (nxt or 0) + 1
            slot_cols.append((i, nxt))
    slot_level_col = col(r"Slot Level\s*$")
    for i, lvl in slot_cols:
        if i >= len(cells) or not re.match(r"^\d+$", cells[i]):
            continue
        if lvl is None and slot_level_col is not None and slot_level_col < len(cells):
            m = ORDINAL_RE.match(cells[slot_level_col])
            lvl = int(m.group(1)) if m else None
        if lvl is not None:
            out["slots"][lvl] = int(cells[i])
    return out

def find_subclass_section(text: str, sub: str):
    """(heading, section_text) of the '### <subclass>' section — word-boundary
    match so 'life' finds 'Life Domain', 'champion' finds 'Champion', 'land'
    finds 'Circle of the Land'. (None, None) when not found."""
    sub_norm = _norm(sub)
    if not sub_norm:
        return None, None
    lines = text.splitlines()
    for i, line in enumerate(lines):
        m = re.match(r"^###\s+(.+?)\s*$", line)
        if not m:
            continue
        head = _norm(m.group(1))
        if head == sub_norm or head.endswith(" " + sub_norm) or head.startswith(sub_norm + " "):
            body = []
            for raw in lines[i + 1:]:
                if re.match(r"^#{2,3}\s", raw):
                    break
                body.append(raw)
            return m.group(1).strip(), "\n".join(body)
    return None, None

def _feature_level(body: str) -> int:
    """The level a subclass feature is granted at, from its own SRD text
    ('Starting at 7th level…'); 1 when the text names no level."""
    m = LEVEL_MARKER_RE.search(body[:300])
    return int(m.group(1)) if m else 1

def subclass_feature_blocks(section_text: str) -> list:
    """[{'name', 'level', 'body'}] for each '#### Feature' heading in a
    subclass section, in file order."""
    out, lines = [], section_text.splitlines()
    for i, line in enumerate(lines):
        m = re.match(r"^####\s+(.+?)\s*$", line)
        if not m:
            continue
        body = []
        for raw in lines[i + 1:]:
            if re.match(r"^#{2,4}\s", raw):
                break
            body.append(raw)
        b = "\n".join(body).strip()
        out.append({"name": m.group(1).strip(), "level": _feature_level(b), "body": b})
    return out

def _bonus_spells(block: dict, char_level: int) -> list:
    """Always-prepared spell names from a subclass '#### … Spells' table
    (e.g. 'Life Domain Spells'), granted at or below the character's level."""
    names = []
    for line in block["body"].splitlines():
        if not line.startswith("|"):
            continue
        cells = _table_cells(line)
        if len(cells) < 2:
            continue
        m = ORDINAL_RE.match(cells[0])
        if m and int(m.group(1)) <= char_level:
            names += [re.sub(r"[*_]", "", nm).strip()
                      for nm in cells[1].split(",") if nm.strip()]
    return names

def subclass_data(meta: dict, prog: dict = None) -> dict:
    """Chosen-subclass features and always-prepared spells at the sheet's
    level: {'heading', 'features': [(name, level, body)], 'spells': [names]}.
    {} when no subclass is recorded or the section isn't in the vendored SRD."""
    sub = str(meta.get("domain") or meta.get("archetype") or "").strip()
    klass = str(meta.get("class", "")).strip()
    if not (sub and klass):
        return {}
    path = RULES / "srd-5.1" / "Classes" / _capital(klass) / f"{_capital(klass)}.md"
    if not path.is_file():
        return {}
    heading, section = find_subclass_section(path.read_text(), sub)
    if section is None:
        return {}
    level = (prog or {}).get("level")
    if level is None:
        try:
            level = int(meta.get("level"))
        except (TypeError, ValueError):
            level = 1
    feats, spells = [], []
    for blk in subclass_feature_blocks(section):
        if blk["level"] > level:
            continue
        if _norm(blk["name"]).endswith(" spells"):
            gained = _bonus_spells(blk, level)
            spells += gained
            body = "\n".join(l for l in blk["body"].splitlines()
                              if not l.startswith("|")).strip()
            if gained:
                body = (body + "\n\n" if body else "") + \
                    "You always have these spells prepared: " + ", ".join(gained)
            blk = {**blk, "body": body or None}
        feats.append((blk["name"], blk["level"], blk["body"]))
    return {"heading": heading, "features": feats, "spells": spells}

def race_trait_blocks(meta: dict):
    """([(name, body, rel)], race) — mechanical racial traits for the sheet's
    race and subrace from the vendored race file. Traits already shown on
    page 1 (scores, speed, languages) or pure flavor (age, alignment, size)
    are skipped. ([], race) when the race isn't vendored."""
    race = str(meta.get("race", "")).strip()
    words = [w for w in re.split(r"[\s-]+", race) if w]
    path = None
    for cand in [race, *reversed(words)]:
        p = RULES / "srd-5.1" / "Races" / f"{_capital(cand)}.md"
        if p.is_file():
            path = p
            break
    if path is None:
        return [], race
    sections, title, buf = [], None, []
    for line in path.read_text().splitlines():
        m = re.match(r"^##\s+(.+?)\s*$", line)
        if m:
            if title is not None:
                sections.append((title, buf))
            title, buf = m.group(1).strip(), []
        elif title is not None:
            buf.append(line)
    if title is not None:
        sections.append((title, buf))
    race_norm, out = _norm(race), []
    for title, buf in sections:
        tnorm = _norm(title)
        # the base '<Race> Traits' section, or the subrace section whose
        # heading names the sheet's race ('High Elf', 'Hill Dwarf', 'Lightfoot')
        if not (tnorm.endswith(" traits") or tnorm == race_norm
                or (tnorm and tnorm in race_norm)):
            continue
        for line in buf:
            m = re.match(r"^_\*\*(.+?)\.\*\*_\s*(.*)$", line.strip())
            if not m:
                continue
            name, body = m.group(1).strip(), m.group(2).strip()
            if _norm(name) in DESCRIPTIVE_TRAITS:
                continue
            out.append((name, body, f"Races/{path.name}"))
    return out, race

def background_feature(meta: dict):
    """(background, label, body, rel) for the sheet's background feature.
    body is None when the background isn't in the vendored SRD — the gap is
    rendered, never hidden. None when no background is recorded."""
    bg = re.sub(r"\s*\(.*?\)\s*$", "", str(meta.get("background", "")).strip()).strip()
    if not bg:
        return None
    path = RULES / "srd-5.1" / "Backgrounds" / f"{_capital(bg)}.md"
    if not path.is_file():
        return bg, f"Background feature: {bg}", None, None
    lines = path.read_text().splitlines()
    for i, line in enumerate(lines):
        m = re.match(r"^##\s+Feature:\s*(.+?)\s*$", line)
        if not m:
            continue
        body = []
        for raw in lines[i + 1:]:
            if re.match(r"^#{1,2}\s", raw):
                break
            if raw.strip():
                body.append(raw.strip())
        return bg, m.group(1).strip(), "\n\n".join(body) or None, f"Backgrounds/{path.name}"
    return bg, f"Background feature: {bg}", None, None

def _core_norms(feature: str) -> set:
    """Dedupe key for one feature label: its most specific segment — table
    notes stripped, then the LAST ':' segment ('fighting style: defense' ->
    {defense}; 'channel divinity: preserve life' -> {preserve life}). The
    generic parent stays separate on purpose, so a recorded *option* never
    hides the base feature's other rules (e.g. Channel Divinity: Turn
    Undead)."""
    base = re.sub(r"\s*\(.*?\)\s*$", "", str(feature).strip())
    core = _norm(base.split(":")[-1].strip())
    return {core} if core else set()

def collect_features(meta: dict, index: dict, prog: dict = None, sub: dict = None):
    """The complete feature plan for the sheet: recorded features plus
    everything derivable from the vendored SRD at the character's level
    (class table, chosen subclass, race, background), grouped by origin.
    Recorded features win — a derived feature whose core names overlap a
    recorded one is dropped (the recorded label carries table specifics).
    Returns [(group title, [(label, detail, source), ...])]."""
    recorded = [str(f) for f in (meta.get("features") or [])]
    recorded_cores = set()
    for f in recorded:
        recorded_cores |= _core_norms(f)
    groups = []
    if recorded:
        groups.append(("Features recorded on the sheet",
                       [feature_detail(f, meta, index) for f in recorded]))
    klass = str(meta.get("class", "")).strip()
    level = (prog or {}).get("level") or 1
    sub_named = str(meta.get("domain") or meta.get("archetype") or "").strip()
    # class-table features ('<Subclass> feature' placeholders stand in for the
    # real names below — unless the subclass isn't resolvable, when the
    # placeholder itself surfaces as the gap)
    if prog and prog.get("features"):
        blocks = []
        for f in prog["features"]:
            if re.match(r"^[\w ]+ feature$", f, re.I) and ((sub or {}).get("features") or not sub_named):
                continue
            if _core_norms(f) & recorded_cores:
                continue
            blocks.append(feature_detail(f, meta, index))
        if blocks:
            groups.append((f"Class features — {klass.title()} {level} (SRD class table)", blocks))
    if sub and sub.get("features"):
        rel = f"SRD: Classes/{_capital(klass)}/{_capital(klass)}.md"
        blocks = [(name, body, rel) for name, lvl, body in sub["features"]
                  if not (_core_norms(name) & recorded_cores)]
        if blocks:
            groups.append((f"{sub['heading']} features", blocks))
    traits, race = race_trait_blocks(meta)
    if traits:
        blocks = [(name, body, f"SRD: {rel}") for name, body, rel in traits
                  if not (_core_norms(name) & recorded_cores)]
        if blocks:
            groups.append((f"Racial traits — {race}", blocks))
    bgf = background_feature(meta)
    if bgf:
        bg, label, body, rel = bgf
        if not (_core_norms(label) & recorded_cores):
            source = f"SRD: {rel}" if rel else "not in the vendored SRD — homebrew/table content"
            groups.append((f"Background — {bg}", [(label, body, source)]))
    return groups


# --------------------------------------------------------------- text helpers

def ability_mod(score: int) -> int:
    return (int(score) - 10) // 2


def signed(n: int) -> str:
    return f"{n:+d}"


def latin(v):
    """Coerce renderable values into the core-font cp1252 range (never crash)."""
    if isinstance(v, str):
        return v.encode("cp1252", "replace").decode("cp1252")
    if isinstance(v, list):
        return [latin(x) for x in v]
    if isinstance(v, dict):
        return {k: latin(x) for k, x in v.items()}
    return v


def body_sections(body: str) -> dict:
    """Split the markdown body into {lowercased '## heading': text}."""
    sections, current, buf = {}, None, []
    for line in body.splitlines():
        m = re.match(r"^##\s+(.+?)\s*$", line)
        if m:
            if current is not None:
                sections[current] = "\n".join(buf).strip()
            current, buf = m.group(1).strip().lower(), []
        elif current is not None:
            buf.append(line)
    if current is not None:
        sections[current] = "\n".join(buf).strip()
    return sections


def prose_sections(body: str) -> dict:
    """{lowercased title: text} for the player-facing sections only — DM notes excluded."""
    sections = body_sections(body)
    return {t: latin(sections[t]) for t in PROSE_SECTIONS if sections.get(t)}


def spell_list(meta: dict, index: dict = None, prog: dict = None, sub: dict = None) -> dict:
    """Full spellcasting state from the sheet (either recorded shape) plus
    what the vendored SRD derives: slots / save DC / attack bonus when
    unrecorded, subclass always-prepared spells, cantrips granted by a
    feature ('high elf cantrip: light'). Derived values are flagged in
    out['derived'] and gaps are reported in out['warnings'] — a player's
    unrecorded spell choice can't be derived, so it stays a warning instead
    of silently missing from the sheet."""
    index = index if index is not None else {}
    out = {"cantrips": [], "spells": [], "dc": None, "attack": None, "slots": {},
           "derived": {"slots": False, "dc": False, "attack": False},
           "bonus_spells": [], "feature_cantrips": [], "warnings": []}
    spells = meta.get("spells")
    if isinstance(spells, dict):
        out["cantrips"] = [str(s) for s in spells.get("cantrips") or []]
        for key in ("spells", "prepared", "known", "spells_known"):
            out["spells"] += [str(s) for s in spells.get(key) or []]
        out["dc"] = spells.get("dc")
        out["attack"] = spells.get("attack")
        out["slots"] = spells.get("slots") or {}
    else:
        out["cantrips"] = [str(s) for s in meta.get("cantrips") or []]
        out["spells"] = [str(s) for s in meta.get("spells_prepared") or []]
        # flat sheets carry spellcasting in a feature note: "spellcasting (WIS, DC 13, attack +5)"
        for f in meta.get("features") or []:
            m = re.match(r"^spellcasting\b.*?\((.*)\)\s*$", str(f), re.I)
            if m:
                dc = re.search(r"DC\s*(\d+)", m.group(1), re.I)
                atk = re.search(r"attack\s*([+-]\d+)", m.group(1), re.I)
                if dc:
                    out["dc"] = int(dc.group(1))
                if atk:
                    out["attack"] = int(atk.group(1))
    # cantrips granted by a recorded feature ("high elf cantrip: light")
    cantrip_norms = {_norm(s) for s in out["cantrips"]}
    for f in meta.get("features") or []:
        low = str(f).lower()
        if "cantrip" in low and ":" in low:
            nm = str(f).split(":", 1)[1].strip()
            if nm and _norm(nm) not in cantrip_norms and resolve_spell(index, nm):
                out["cantrips"].append(nm)
                out["feature_cantrips"].append(nm)
                cantrip_norms.add(_norm(nm))
    # subclass always-prepared spells (e.g. domain spells) not already listed
    spell_norms = {_norm(s) for s in out["spells"]}
    for nm in (sub or {}).get("spells") or []:
        if _norm(nm) not in spell_norms:
            out["bonus_spells"].append(nm)
            spell_norms.add(_norm(nm))
    # de-dup, preserve order
    for key in ("cantrips", "spells"):
        seen, uniq = set(), []
        for s in out[key]:
            if s.lower() not in seen:
                seen.add(s.lower())
                uniq.append(s)
        out[key] = uniq
    # derivations from the class table / ability scores
    klass = str(meta.get("class", "")).strip().lower()
    level = (prog or {}).get("level")
    if not out["slots"] and prog and prog.get("slots"):
        out["slots"] = dict(prog["slots"])
        out["derived"]["slots"] = True
    if out["dc"] is None or out["attack"] is None:
        ability = SPELL_ABILITY_BY_CLASS.get(klass)
        scores = meta.get("abilities") or {}
        key = ability.lower() if ability else ""
        try:
            prof = int(meta.get("proficiency_bonus") or 0)
        except (TypeError, ValueError):
            prof = 0
        if ability and key in scores and prof:
            mod = ability_mod(int(scores[key]))
            if out["dc"] is None:
                out["dc"] = 8 + prof + mod
                out["derived"]["dc"] = True
            if out["attack"] is None:
                out["attack"] = prof + mod
                out["derived"]["attack"] = True
    # gap warnings — surfaced, never hidden
    known = (prog or {}).get("cantrips_known")
    if isinstance(known, int) and len(out["cantrips"]) < known:
        out["warnings"].append(
            f"sheet records {len(out['cantrips'])} cantrips; the {klass} class "
            f"table grants {known} known at level {level}")
    if klass in SPELL_ABILITY_BY_CLASS and not (out["cantrips"] or out["spells"]
                                                or out["bonus_spells"]):
        out["warnings"].append(
            f"{klass} is a spellcaster but no spells are recorded on the sheet")
    return out


def spellcasting_ability(meta: dict) -> str:
    klass = str(meta.get("class", "")).strip().lower()
    return SPELL_ABILITY_BY_CLASS.get(klass, "")


# --------------------------------------------------------------- pdf primitives

def set_col(pdf, col: int):
    """Move the cursor to a column's left edge (keeps current y)."""
    pdf.set_xy(MARGIN + col * (COL_W + COL_GAP), pdf.get_y())


def col_x(col: int) -> float:
    return MARGIN + col * (COL_W + COL_GAP)


def box(pdf, x, y, w, h):
    pdf.rect(x, y, w, h)


def labeled_box(pdf, x, y, w, h, label, value, value_size=BODY,
                value_align="C", value_bold=True, y_label=2.6):
    """Official-sheet style: tiny label in the top-left inside the border,
    value below it (centered by default). Returns nothing; caller tracks y."""
    box(pdf, x, y, w, h)
    pdf.set_font("Helvetica", "", TINY)
    pdf.set_xy(x + 0.8, y + y_label - 2.6)
    pdf.cell(w - 1.6, 2.4, latin(label).upper(), align="L")
    pdf.set_font("Helvetica", "B" if value_bold else "", value_size)
    pdf.set_xy(x + 0.8, y + y_label)
    pdf.cell(w - 1.6, h - y_label, latin(str(value)), align=value_align)


def titled_box(pdf, col, y, title, h):
    """Bordered box with a small ALL-CAPS title strip; returns (y_content)."""
    x = col_x(col)
    box(pdf, x, y, COL_W, h)
    pdf.set_font("Helvetica", "B", TINY)
    pdf.set_xy(x + 1.2, y + 0.6)
    pdf.cell(COL_W - 2.4, 2.6, latin(title).upper())
    pdf.line(x + 1.2, y + 3.6, x + COL_W - 1.2, y + 3.6)
    return y + 4.4


def dot_rows(pdf, col, y, rows, row_h=3.8, size=SMALL, dot_col=4.5):
    """'• Name   +5' rows inside the box the caller opened. Returns new y."""
    x = col_x(col)
    pdf.set_font("Helvetica", "", size)
    for name, prof, value in rows:
        pdf.set_xy(x + 1.2, y)
        pdf.cell(dot_col, row_h, "•" if prof else "", align="C")
        pdf.set_xy(x + 1.2 + dot_col, y)
        pdf.cell(COL_W - 2.4 - dot_col - 10, row_h, latin(name))
        pdf.set_xy(x + COL_W - 1.2 - 10, y)
        pdf.cell(10, row_h, signed(value) if isinstance(value, int) else str(value),
                 align="R")
        y += row_h
    return y


def wrapped(pdf, x, y, w, text, size=SMALL, h=3.4, markdown=False) -> float:
    """Multi-line text at explicit position; returns the new y."""
    pdf.set_font("Helvetica", "", size)
    pdf.set_xy(x, y)
    pdf.multi_cell(w, h, text, markdown=markdown)
    return pdf.get_y()


def heading(pdf, title):
    """Flowing-page section heading (details pages)."""
    pdf.ln(1.5)
    pdf.set_font("Helvetica", "B", 10)
    pdf.cell(0, 5, title.upper(), new_x="LMARGIN", new_y="NEXT")
    pdf.set_line_width(0.25)
    pdf.line(MARGIN, pdf.get_y(), PAGE_W - MARGIN, pdf.get_y())
    pdf.ln(1.2)


def detail_block(pdf, name: str, detail: str, source: str):
    """One feature detail: bold name line, source tag, indented rule text."""
    pdf.ln(0.5)
    pdf.set_font("Helvetica", "B", 9.5)
    pdf.cell(0, 4.6, name, new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "I", 7)
    pdf.cell(0, 3.2, source, new_x="LMARGIN", new_y="NEXT")
    if detail:
        pdf.set_font("Helvetica", "", DETAIL_SIZE)
        for para in detail.split("\n\n"):
            para = para.strip()
            if not para:
                continue
            pdf.multi_cell(0, DETAIL_H, latin(para))
            pdf.ln(0.4)
    else:
        pdf.set_font("Helvetica", "I", DETAIL_SIZE)
        pdf.multi_cell(0, DETAIL_H,
                       "(not in the vendored SRD — homebrew/table content)")
    pdf.ln(0.8)


# --------------------------------------------------------------- page 1

def header(pdf, meta):
    """Name + official-style identity boxes across the top. Returns start y."""
    pdf.set_font("Helvetica", "B", 16)
    pdf.cell(0, 7, latin(meta.get("name", "?")), new_x="LMARGIN", new_y="NEXT")
    klass = str(meta.get("class", "?"))
    if meta.get("archetype") or meta.get("domain"):
        klass += f" ({meta.get('archetype') or meta.get('domain')})"
    fields = [(f"{klass}", "class & level"),
              (str(meta.get("background", "?")), "background"),
              (str(meta.get("player", "?")), "player"),
              (str(meta.get("race", "?")), "race"),
              (str(meta.get("alignment", "?")), "alignment"),
              (f"{meta.get('xp', '?')} ({meta.get('status', 'active')})", "xp / status")]
    w = (USABLE_W - 5) / 6
    y = pdf.get_y() + 0.8
    for i, (value, label) in enumerate(fields):
        labeled_box(pdf, MARGIN + i * (w + 1), y, w, 10.5, label, value,
                    value_size=7.5, y_label=2.4)
    return y + 12.5


def abilities_column(pdf, meta, y):
    """Left column: ability blocks, inspiration/proficiency, saves, skills,
    passive perception, languages. Returns final y (for diagnostics)."""
    prof = int(meta.get("proficiency_bonus", 0) or 0)
    prof_skills = {str(s).lower() for s in meta.get("skills") or []}
    prof_saves = {str(s).lower() for s in meta.get("saving_throws") or []}
    scores = meta.get("abilities", {})

    for i, key in enumerate(ABILITY_KEYS):
        score = int(scores.get(key, 0))
        x = col_x(0)
        box(pdf, x, y, COL_W, 14)
        pdf.set_font("Helvetica", "", TINY)
        pdf.set_xy(x + 1, y + 0.5)
        pdf.cell(COL_W - 13, 2.4, latin(ABILITY_TITLES[key]).upper())
        pdf.set_font("Helvetica", "B", 12)
        pdf.set_xy(x + 1, y + 3.2)
        pdf.cell(COL_W - 13, 8, str(score), align="C")
        # modifier sub-box on the right
        box(pdf, x + COL_W - 12, y + 3.2, 11, 9)
        pdf.set_font("Helvetica", "B", 9.5)
        pdf.set_xy(x + COL_W - 12, y + 3.2)
        pdf.cell(11, 9, signed(ability_mod(score)), align="C")
        y += 15.2

    # inspiration + proficiency
    w2 = (COL_W - 1.5) / 2
    labeled_box(pdf, col_x(0), y, w2, 9, "Inspiration", meta.get("inspiration", ""),
                value_size=8)
    labeled_box(pdf, col_x(0) + w2 + 1.5, y, w2, 9, "Proficiency bonus",
                signed(prof), value_size=8)
    y += 11

    # saving throws box
    y2 = titled_box(pdf, 0, y, "Saving throws", 4.4 + 6 * 3.8 + 2)
    rows = [(key.upper(), key in prof_saves, ability_mod(int(scores.get(key, 0))) + (prof if key in prof_saves else 0))
            for key in ABILITY_KEYS]
    y = dot_rows(pdf, 0, y2, rows) + 2

    # skills box
    y2 = titled_box(pdf, 0, y, "Skills", 4.4 + len(SKILLS) * 3.8 + 2)
    rows = [(name, name.lower() in prof_skills,
             ability_mod(int(scores.get(ab, 0))) + (prof if name.lower() in prof_skills else 0))
            for name, ab in SKILLS]
    y = dot_rows(pdf, 0, y2, rows) + 2

    senses = meta.get("senses") or {}
    pp = senses.get("passive_perception", "?")
    y2 = titled_box(pdf, 0, y, "Passive perception", 4.4 + 6 + 2)
    pdf.set_font("Helvetica", "B", BODY)
    pdf.set_xy(col_x(0) + 1.2, y2)
    pdf.cell(COL_W - 2.4, 6, str(pp), align="C")
    y += 12.6

    langs = meta.get("languages") or []
    dv = senses.get("darkvision")
    extra = f" · darkvision {dv} ft" if dv else ""
    y2 = titled_box(pdf, 0, y, "Languages & senses", 4.4 + 6 + 2)
    pdf.set_font("Helvetica", "", SMALL)
    pdf.set_xy(col_x(0) + 1.2, y2)
    pdf.multi_cell(COL_W - 2.4, 3.4,
                   latin(", ".join(langs) if langs else "—") + latin(extra))
    return pdf.get_y() + 2


def combat_column(pdf, meta, y):
    """Middle column: AC/init/speed, HP, hit dice + death saves, attacks,
    equipment & coin. Returns final y."""
    hp = meta.get("hp", {}) if isinstance(meta.get("hp"), dict) else {}
    hd = meta.get("hit_dice", {}) if isinstance(meta.get("hit_dice"), dict) else {}
    ds = meta.get("deathsaves", {}) if isinstance(meta.get("deathsaves"), dict) else {}

    w3 = (COL_W - 2 * 1.5) / 3
    for i, (label, value) in enumerate(
            (("Armor class", meta.get("ac", "?")),
             ("Initiative", signed(int(meta.get("initiative_mod", 0) or 0))),
             ("Speed", f"{meta.get('speed', '?')} ft"))):
        labeled_box(pdf, col_x(1) + i * (w3 + 1.5), y, w3, 10, label, value,
                    value_size=9)
    y += 12

    labeled_box(pdf, col_x(1), y, w3, 12, "Hit points",
                f"{hp.get('current', '?')}/{hp.get('max', '?')}", value_size=9)
    labeled_box(pdf, col_x(1) + w3 + 1.5, y, COL_W - w3 - 1.5, 12, "Temp hit points",
                f"+{hp.get('temp', 0)}" if hp.get("temp") else "—", value_size=9)
    y += 14

    # hit dice + death saves box
    y2 = titled_box(pdf, 1, y, "Hit dice & death saves", 4.4 + 14 + 2)
    pdf.set_font("Helvetica", "", SMALL)
    pdf.set_xy(col_x(1) + 1.2, y2)
    pdf.cell(COL_W - 2.4, 3.6, f"Total: {hd.get('total', '?')} × "
                               f"{hd.get('die', '?')} — remaining: "
                               f"{hd.get('remaining', '?')}")
    y2 += 4
    pdf.set_xy(col_x(1) + 1.2, y2)
    pdf.cell(COL_W - 2.4, 3.6, "Death saves: "
                               f"{ds.get('successes', 0)} success / "
                               f"{ds.get('failures', 0)} failure")
    y += 21

    # attacks box
    attacks = [a for a in (meta.get("attacks") or []) if isinstance(a, dict)]
    rows_h = max(len(attacks), 2) * 6.2 + 6
    y2 = titled_box(pdf, 1, y, "Attacks", rows_h)
    widths = (26, 9, COL_W - 35 - 2.4)
    pdf.set_font("Helvetica", "B", TINY)
    pdf.set_xy(col_x(1) + 1.2, y2)
    for wdt, head in zip(widths, ("NAME", "BONUS", "DAMAGE / NOTES")):
        pdf.cell(wdt, 3, head)
    y2 += 3.4
    pdf.set_font("Helvetica", "", SMALL)
    for atk in attacks:
        name = str(atk.get("name", "?"))
        bonus = atk.get("bonus", "")
        bonus = signed(bonus) if isinstance(bonus, int) else str(bonus)
        notes = attack_notes(atk)
        while pdf.get_string_width(name) > widths[0] - 1:
            name = name[:-4] + "..."
        while pdf.get_string_width(notes) > widths[2] - 1:
            notes = notes[:-4] + "..."
        pdf.set_xy(col_x(1) + 1.2, y2)
        pdf.cell(widths[0], 6, name)
        pdf.cell(widths[1], 6, bonus, align="C")
        pdf.cell(widths[2], 6, notes)
        y2 += 6.2
    y = max(y2, y + rows_h) + 2.5

    # equipment + coin box
    equip = meta.get("equipment") or []
    coin = meta.get("coin") or {}
    coin_items = []
    if isinstance(coin, dict):
        order = ["pp", "gp", "sp", "cp"]
        coin_items = [f"{coin[k]} {k}" for k in order if coin.get(k)]
        coin_items += [f"{v} {k}" for k, v in coin.items() if k not in order and v]
    est = 4.4 + (len(equip) + bool(coin_items)) * 3.4 + 4
    y2 = titled_box(pdf, 1, y, "Equipment & coin", est)
    pdf.set_font("Helvetica", "", SMALL)
    for item in equip:
        pdf.set_xy(col_x(1) + 1.2, y2)
        pdf.cell(COL_W - 2.4, 3.4, latin(f"• {item}"))
        y2 += 3.4
    if coin_items:
        pdf.set_xy(col_x(1) + 1.2, y2)
        pdf.multi_cell(COL_W - 2.4, 3.4, latin("Coin: " + " · ".join(coin_items)))
        y2 = pdf.get_y()
    return max(y2 + 2, y + est)


def traits_column(pdf, meta, labels: list, body_prose: dict, y):
    """Right column: appearance, personality & bonds, features & traits list
    (recorded + derived). Returns final y."""
    y = prose_box(pdf, 2, y, "Appearance", body_prose.get("appearance", ""))
    y = prose_box(pdf, 2, y, "Personality & bonds", body_prose.get("personality & bonds", "")) \
        if body_prose.get("personality & bonds") else y
    if labels:
        est = 4.4 + len(labels) * 6.4 + 2
        y2 = titled_box(pdf, 2, y, "Features & traits (details inside)", est)
        pdf.set_font("Helvetica", "", SMALL)
        for f in labels:
            while pdf.get_string_width(f) > COL_W - 4:
                f = f[:-4] + "..."
            pdf.set_xy(col_x(2) + 1.2, y2)
            pdf.cell(COL_W - 2.4, 6.4, f"• {f}")
            y2 += 6.4
        y = y2 + 2
    return y


def prose_box(pdf, col, y, title, text):
    """Bordered box with a title and wrapped prose; grows with content.
    Returns new y (guard: stops at BOTTOM)."""
    if not text:
        return y
    w = COL_W - 2.4
    pdf.set_font("Helvetica", "", SMALL)
    # estimate height so the border can be drawn first
    lines = 0
    for para in text.split("\n"):
        lines += max(1, -(-pdf.get_string_width(latin(para)) // (w - 1)))
        lines += 0.3
    h = 4.4 + max(lines, 1) * 3.4 + 2
    h = min(h, BOTTOM - 4 - y)
    y2 = titled_box(pdf, col, y, title, h)
    # fpdf2 markdown knows __bold__, not single-asterisk italics
    text = re.sub(r"(?<!\*)\*(?!\*)([^*\n]+)\*(?!\*)", r"__\1__", text)
    pdf.set_xy(col_x(col) + 1.2, y2)
    pdf.multi_cell(w, 3.4, text, markdown=True)
    return max(pdf.get_y() + 2, y + h)


def attack_notes(atk: dict) -> str:
    """'1d8+3 bludgeoning · versatile 1d10+3' — everything past name/bonus."""
    parts = [str(atk.get("damage", "?"))]
    for k, v in atk.items():
        if k not in ("name", "bonus", "damage") and v not in (None, "", 0, False):
            parts.append(f"{k} {v}")
    return " · ".join(parts)


def render_page1(pdf, meta, labels, body_prose):
    pdf.add_page()
    pdf.set_auto_page_break(False)  # explicit 3-column layout; no auto breaks
    pdf.set_line_width(0.2)
    y_start = header(pdf, meta)
    y = {0: y_start, 1: y_start, 2: y_start}
    y[0] = abilities_column(pdf, meta, y[0])
    y[1] = combat_column(pdf, meta, y[1])
    y[2] = traits_column(pdf, meta, labels, body_prose, y[2])
    overflow = [f"col{i}:{v:.0f}" for i, v in y.items() if v > BOTTOM]
    if overflow:
        print(f"warning: page 1 columns tight ({', '.join(overflow)}; "
              f"limit {BOTTOM:.0f}) — check the PDF", file=sys.stderr)
    return max(y.values())


# --------------------------------------------------------------- spell page

def render_spells(pdf, meta, lists: dict, index: dict, sub: dict = None):
    """Official-style spellcasting page(s): stat boxes, slots, spell table
    with a compact description under each entry. Always rendered for a known
    caster class — a caster with nothing recorded gets the stat boxes (slots
    / DC / attack derived where possible) plus an explicit 'not recorded'
    line, so the gap shows instead of the page silently missing. Returns
    pages used."""
    klass = str(meta.get("class", "")).strip().lower()
    caster = klass in SPELL_ABILITY_BY_CLASS
    if not (lists["cantrips"] or lists["spells"] or lists["bonus_spells"]
            or lists["slots"] or caster):
        return 0
    pdf.add_page()
    pdf.set_auto_page_break(True, margin=MARGIN)
    pdf.set_line_width(0.2)

    pdf.set_font("Helvetica", "B", 13)
    pdf.cell(0, 7, "Spellcasting", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(1)

    ability = spellcasting_ability(meta)
    boxes = [("Spellcasting class", str(meta.get("class", "?")).title()),
             ("Spellcasting level", str(meta.get("level", "?"))),
             ("Spellcasting ability", ability or "?"),
             ("Spell save DC", lists["dc"] if lists["dc"] is not None else "—"),
             ("Spell attack bonus",
              signed(lists["attack"]) if isinstance(lists["attack"], int) else "—")]
    w = (USABLE_W - 4 * 1.5) / 5
    y = pdf.get_y()
    for i, (label, value) in enumerate(boxes):
        labeled_box(pdf, MARGIN + i * (w + 1.5), y, w, 10.5, label, value,
                    value_size=9)
    y += 12.5

    # derivation notes — every derived value says so on the sheet
    notes = []
    if lists["derived"]["slots"]:
        notes.append("spell slots derived from the class table — none recorded on the sheet")
    if lists["derived"]["dc"] or lists["derived"]["attack"]:
        notes.append("save DC / attack bonus derived from ability scores and "
                     "proficiency — not recorded on the sheet")
    if lists["feature_cantrips"]:
        notes.append("cantrip(s) granted by a feature: " + ", ".join(lists["feature_cantrips"]))
    pdf.set_font("Helvetica", "I", SMALL)
    for n in notes:
        pdf.set_xy(MARGIN, y)
        pdf.cell(0, 4, f"({n})", new_x="LMARGIN", new_y="NEXT")
        y += 4.5

    if lists["slots"]:
        slot_items = sorted(lists["slots"].items(), key=lambda kv: int(kv[0]))
        w = (USABLE_W - (len(slot_items) - 1) * 1.5) / len(slot_items)
        for i, (lvl, total) in enumerate(slot_items):
            labeled_box(pdf, MARGIN + i * (w + 1.5), y, w, 10.5,
                        f"Slot level {lvl}", f"{total} slots", value_size=9)
        y += 12.5
    else:
        pdf.set_font("Helvetica", "I", SMALL)
        pdf.set_xy(MARGIN, y)
        pdf.cell(0, 4, "(spell slots not recorded on this sheet)", new_x="LMARGIN", new_y="NEXT")
        y += 5.5

    pdf.set_y(y)
    if not (lists["cantrips"] or lists["spells"] or lists["bonus_spells"]):
        pdf.set_font("Helvetica", "I", SMALL)
        pdf.cell(0, 4, "— no spells recorded on this sheet —",
                 new_x="LMARGIN", new_y="NEXT")
    else:
        spell_table(pdf, lists["cantrips"], "Cantrips", index)
        spell_table(pdf, lists["spells"], "Spells", index)
        if lists["bonus_spells"]:
            heading = sub.get("heading") if sub else None
            title = f"{heading} spells — always prepared" if heading \
                else "Bonus spells — always prepared"
            spell_table(pdf, lists["bonus_spells"], title, index)
    return pdf.pages_count


def spell_table(pdf, names: list, title: str, index: dict):
    """One spell group in official columns; description line under each row."""
    if not names:
        return
    pdf.ln(1)
    pdf.set_font("Helvetica", "BI", 9.5)
    pdf.cell(0, 4.6, title, new_x="LMARGIN", new_y="NEXT")
    pdf.ln(0.5)
    widths = (52, 26, 30, 22, USABLE_W - 130)
    heads = ("NAME", "CASTING TIME", "RANGE", "COMPONENTS", "DURATION")
    pdf.set_font("Helvetica", "B", TINY)
    for wdt, head in zip(widths, heads):
        pdf.cell(wdt, 4, f" {head}", border=1,
                 new_x="RIGHT" if head != "DURATION" else "LMARGIN",
                 new_y="NEXT" if head == "DURATION" else "TOP")
    pdf.set_font("Helvetica", "", SMALL)
    unresolved = []
    for name in names:
        hit = resolve_spell(index, name)
        if not hit:
            unresolved.append(name)
        spell = parse_spell_file(hit[1]) if hit else None
        m = spell_meta_dict(spell) if spell else {}
        row = [name if hit else f"{name} *",
               m.get("casting_time", "—"), m.get("range", "—"),
               m.get("components", "—"), m.get("duration", "—")]
        pdf.set_font("Helvetica", "B", SMALL)
        pdf.cell(widths[0], 5, f" {latin(row[0])}", border=1,
                 new_x="RIGHT", new_y="TOP")
        pdf.set_font("Helvetica", "", SMALL)
        for wdt, val in zip(widths[1:], row[1:]):
            val = latin(str(val))
            while pdf.get_string_width(val) > wdt - 2:
                val = val[:-4] + "..."
            pdf.cell(wdt, 5, f" {val}", border=1,
                     new_x="RIGHT" if wdt != widths[-1] else "LMARGIN",
                     new_y="NEXT" if wdt == widths[-1] else "TOP")
        if spell and spell["description"]:
            pdf.set_font("Helvetica", "", 7.2)
            pdf.multi_cell(0, 3.1, latin(spell["description"]))
            pdf.ln(0.6)
        else:
            pdf.ln(0.8)
    if unresolved:
        pdf.set_font("Helvetica", "I", TINY)
        pdf.cell(0, 3, "* not resolved in the vendored SRD — details on the sheet only",
                 new_x="LMARGIN", new_y="NEXT")


# --------------------------------------------------------------- details pages

def render_details(pdf, groups: list):
    """Feature/ability detail pages: every feature grouped by origin (sheet /
    class table / subclass / race / background) with its full SRD rule text."""
    if not groups:
        return 0
    pdf.add_page()
    pdf.set_auto_page_break(True, margin=MARGIN)
    pdf.set_line_width(0.2)
    heading(pdf, "Features & abilities — details")
    for title, blocks in groups:
        heading(pdf, title)
        for label, detail, source in blocks:
            detail_block(pdf, latin(label), detail, source)
    return pdf.pages_count


# --------------------------------------------------------------- render

def render(meta, body, out_path: Path) -> int:
    index = load_rules_index()
    pdf = FPDF(orientation="P", unit="mm", format="A4")
    pdf.core_fonts_encoding = "cp1252"  # core fonts: cover — ’ “ ” etc., latin() covers the rest
    pdf.set_margins(MARGIN, MARGIN, MARGIN)
    pdf.set_text_color(0, 0, 0)
    pdf.set_draw_color(0, 0, 0)
    pdf.set_title(f"{meta.get('name', 'Character')} — character sheet")

    prog = class_progression(meta)
    sub = subclass_data(meta, prog)
    groups = collect_features(meta, index, prog, sub)
    labels = [block[0] for _, blocks in groups for block in blocks]
    lists = spell_list(meta, index, prog, sub)

    body_prose = prose_sections(body)
    render_page1(pdf, meta, labels, body_prose)
    pages = 1
    pages = max(pages, render_spells(pdf, meta, lists, index, sub))
    pages = max(pages, render_details(pdf, groups))

    for w in lists["warnings"]:
        print(f"warning: {w}", file=sys.stderr)

    pdf.output(str(out_path))
    return pdf.pages_count


# --------------------------------------------------------------- cli

def main() -> int:
    args = sys.argv[1:]
    if not args or len(args) > 2:
        print("usage: .venv/bin/python scripts/export-character-sheet.py "
              "<character-slug> [campaign-slug]", file=sys.stderr)
        return 1
    slug, camp = args[0], (args[1] if len(args) > 1 else _ledger.active_campaign())
    known = {c for c, _ in _ledger.campaigns()}
    if camp not in known:
        print(f"error: no campaign '{camp}' — run scripts/list-campaigns.py", file=sys.stderr)
        return 1
    sheet = _ledger.LEDGER / "campaigns" / camp / "characters" / f"{slug}.md"
    if not sheet.exists():
        have = [p.stem for p in sorted((_ledger.LEDGER / "campaigns" / camp / "characters").glob("*.md"))] \
            if (_ledger.LEDGER / "campaigns" / camp / "characters").is_dir() else []
        print(f"error: no character '{slug}' in '{camp}' — available: "
              f"{', '.join(have) or 'none yet'}", file=sys.stderr)
        return 1
    if FPDF is None:
        print("error: fpdf2 is not installed — PDF export is an optional feature; "
              "bootstrap it with the /setup skill (it pip-installs fpdf2 into .venv/)",
              file=sys.stderr)
        return 1
    try:
        meta, body = _ledger.load(sheet)
    except ValueError as exc:
        print(f"error: {sheet} has malformed frontmatter — {exc}",
              file=sys.stderr)
        return 1
    out_dir = _ledger.LEDGER / "campaigns" / camp / "exports"
    out_dir.mkdir(parents=True, exist_ok=True)
    out = out_dir / f"{sheet.stem}.pdf"
    pages = render(latin(meta), body, out)
    print(f"wrote {out} ({pages} pages, A4 portrait)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
