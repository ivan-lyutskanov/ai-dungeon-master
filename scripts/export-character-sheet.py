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

- **Precision — derived, never invented** — a sheet's `features:` list is
  routinely sparser than what the character actually has, so the exporter
  derives the rest from the vendored SRD at export time (this resolution and
  derivation layer ships unchanged from the earlier precision fix).
- **HTML + CSS rendering** — the sheet is authored as HTML with a
  classic-parchment stylesheet (the approved prototype direction: Cinzel
  display type, EB Garamond body, double-ruled panels, crimson values — both
  SIL OFL fonts vendored under scripts/sheet-assets/fonts/) and rendered to
  A4 PDF by WeasyPrint. CSS grid/flex replaces the old hand-computed
  millimetre coordinates, so text never kisses a border: every panel
  carries its own padding.

SRD-cited text stays inside the generated PDF (a gitignored derived
artifact) — this script copies nothing into the repo.

Optional feature: needs weasyprint in .venv/ plus the system Pango library
(bootstrap with the /setup skill, requirements registry id
`pdf-character-sheets`). The game is fully playable without it. Run with the
project venv python:  .venv/bin/python scripts/...

Usage:  <venv-python> scripts/export-character-sheet.py <character-slug> [campaign-slug]
        (.venv/bin/python on Linux/macOS, .venv/Scripts/python on Windows)

Output: ledger/campaigns/<campaign>/exports/<character-slug>.pdf (overwritten
on re-export; gitignored derived snapshot). Saved locally only — delivery is
the host's business.

Exit codes: 0 = PDF written; 1 = error.
"""
import html
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _ledger  # noqa: E402

try:
    from weasyprint import HTML as WP_HTML
except ImportError:
    WP_HTML = None

ROOT = _ledger.ROOT
RULES = ROOT / "rules"
INDEX = RULES / "index"
ASSETS = Path(__file__).resolve().parent / "sheet-assets"
ABILITY_KEYS = ["str", "dex", "con", "int", "wis", "cha"]
ABILITY_TITLES = {"str": "Strength (STR)", "dex": "Dexterity (DEX)",
                  "con": "Constitution (CON)", "int": "Intelligence (INT)",
                  "wis": "Wisdom (WIS)", "cha": "Charisma (CHA)"}
PROSE_SECTIONS = ("appearance", "personality & bonds")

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
    return {t: sections[t] for t in PROSE_SECTIONS if sections.get(t)}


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



# --------------------------------------------------------------- html layer
# Classic parchment (the approved prototype direction): Cinzel display type,
# EB Garamond body, parchment ground, double-ruled panels, crimson values.
# CSS grid/flex owns the layout — no hand-computed coordinates, and every
# panel pads its own text, so nothing ever kisses a border. Fonts are
# vendored SIL OFL files (licenses beside them) so the approved look is
# identical on every machine.


def attack_notes(atk: dict) -> str:
    """'1d8+3 bludgeoning · versatile 1d10+3' — everything past name/bonus."""
    parts = [str(atk.get("damage", "?"))]
    for k, v in atk.items():
        if k not in ("name", "bonus", "damage") and v not in (None, "", 0, False):
            parts.append(f"{k} {v}")
    return " · ".join(parts)


def esc(v) -> str:
    """HTML-escape any renderable value (never crash, never inject)."""
    return html.escape(str(v), quote=True)


def md_inline(text: str) -> str:
    """Inline markdown -> HTML: **bold**, then single-asterisk *italic*.
    Escaped first, so tags can never come from ledger or SRD data."""
    out = esc(text)
    out = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", out, flags=re.S)
    out = re.sub(r"(?<!\*)\*([^*\n]+)\*(?!\*)", r"<i>\1</i>", out)
    # vendored spell text italic-wraps some labels as _**At Higher Levels.**_
    out = re.sub(r"(?<![\w_])_(.+?)_(?![\w_])", r"<i>\1</i>", out, flags=re.S)
    return out


def _md_table(rows: list) -> str:
    rows = [r for r in rows if not all(re.fullmatch(r"[-: ]*", c or " ") for c in r)]
    if not rows:
        return ""
    out = ["<table><tr>" + "".join(f"<th>{md_inline(c)}</th>" for c in rows[0]) + "</tr>"]
    for r in rows[1:]:
        out.append("<tr>" + "".join(f"<td>{md_inline(c)}</td>" for c in r) + "</tr>")
    out.append("</table>")
    return "".join(out)


def md_blocks(text: str) -> str:
    """Block markdown -> HTML for detail/prose bodies: paragraphs, '- ' bullet
    lists, '|'-tables and the deeper '###' subsection headings the section
    parser keeps as text. Unknown constructs stay as escaped prose."""
    if not text:
        return ""
    lines = text.split("\n")
    out, i = [], 0
    while i < len(lines):
        line = lines[i]
        if not line.strip():
            i += 1
            continue
        if line.lstrip().startswith("|"):
            rows = []
            while i < len(lines) and lines[i].lstrip().startswith("|"):
                rows.append([c.strip() for c in lines[i].strip().strip("|").split("|")])
                i += 1
            out.append(_md_table(rows))
            continue
        if re.match(r"^\s*-\s+", line):
            items = []
            while i < len(lines) and re.match(r"^\s*-\s+", lines[i]):
                items.append(md_inline(re.sub(r"^\s*-\s+", "", lines[i])))
                i += 1
            out.append("<ul>" + "".join(f"<li>{it}</li>" for it in items) + "</ul>")
            continue
        m = re.match(r"^#{2,6}\s+(.+?)\s*$", line)
        if m:
            out.append(f'<div class="md-h">{md_inline(m.group(1))}</div>')
            i += 1
            continue
        para = [line.strip()]
        i += 1
        while i < len(lines) and lines[i].strip() \
                and not re.match(r"^\s*[-|#]", lines[i]):
            para.append(lines[i].strip())
            i += 1
        out.append("<p>" + md_inline(" ".join(para)) + "</p>")
    return "\n".join(out)


SHEET_CSS = """
/* ---------- classic parchment — print (WeasyPrint, A4) ---------- */
@font-face { font-family: 'Cinzel'; src: url('sheet-assets/fonts/Cinzel.ttf')
  format('truetype'); font-weight: 400 900; }
@font-face { font-family: 'EB Garamond'; src: url('sheet-assets/fonts/EBGaramond.ttf')
  format('truetype'); font-weight: 400 800; }

@page { size: A4; margin: 9mm; }
html { background: radial-gradient(130% 100% at 50% 0%,
  #f9f3e3 0%, #f2e9d3 55%, #ecdfc3 100%); }
*, *::before, *::after { box-sizing: border-box; }
body { margin: 0; color: #3b2f21; font-family: 'EB Garamond', Georgia, serif;
  font-variant-numeric: tabular-nums; font-size: 11px; line-height: 1.42; }
.page { page-break-after: always; }
.page:last-child { page-break-after: auto; }

/* header */
.cs-name { margin: 0; font-family: 'Cinzel', 'EB Garamond', serif; font-weight: 700;
  color: #33281a; font-size: 23px; line-height: 1.15; letter-spacing: .04em; }
.cs-sub { margin-top: 3px; color: #8a2b1d; font-family: 'Cinzel', serif; font-weight: 600;
  font-size: 11px; letter-spacing: .14em; text-transform: uppercase; }
.cs-id-grid { display: grid; grid-template-columns: repeat(5, 1fr); gap: 6px; margin-top: 12px; }
.cs-id { background: rgba(255,252,240,.55); border: 1px solid #b3a482; border-radius: 6px;
  padding: 5px 8px 6px; min-width: 0; }
.cs-id b { display: block; font-size: 8px; letter-spacing: .12em; text-transform: uppercase;
  opacity: .75; font-weight: 600; color: #7a6a4c; }
.cs-id span { display: block; font-size: 11px; font-weight: 600; margin-top: 2px; }
.cs-rule { height: 5px; margin-top: 10px; border-top: 1.5px solid #8a7a58;
  border-bottom: 1px solid #8a7a58; position: relative; }
.cs-rule::after { content: "\\2726"; position: absolute; left: 50%; top: -9px;
  transform: translateX(-50%); background: #f2e9d3; padding: 0 8px;
  color: #8a2b1d; font-size: 11px; }

/* three-column official form */
.cs-cols { display: grid; grid-template-columns: 1.06fr 1fr 1.06fr; gap: 9px; margin-top: 12px; }
.cs-col { display: flex; flex-direction: column; gap: 9px; min-width: 0; }
.cs-panel, .cs-stat, .cs-ab, .cs-spells { background: rgba(255,251,238,.6);
  border: 1px solid #9c8b64; box-shadow: inset 0 0 0 2.5px rgba(242,233,211,.9);
  border-radius: 8px; padding: 8px 10px 9px; min-width: 0; }
.cs-stat, .cs-ab { box-shadow: inset 0 0 0 2px rgba(242,233,211,.85); text-align: center; }
.cs-h { color: #6d5c3d; font-family: 'Cinzel', serif; font-weight: 700; letter-spacing: .2em;
  font-size: 9px; text-transform: uppercase; margin: 0 0 5px; }
.cs-panel .cs-h::after { content: ""; display: block; height: 1px; background: #b3a482;
  margin-top: 5px; opacity: .7; }

/* dotted-leader rows (saves, skills, hit dice, languages) */
.cs-row { display: flex; align-items: baseline; gap: 6px; font-size: 11px;
  line-height: 1.38; padding: 0.5px 0; }
.cs-row .cs-leader { flex: 1; border-bottom: 1px dotted currentColor; opacity: .35;
  transform: translateY(-3px); min-width: 8px; }
.cs-val { color: #8a2b1d; font-weight: 700; }
.cs-prof { color: #8a2b1d; width: 10px; display: inline-block; text-align: center; }
.cs-prof::before { content: "\\25C6"; font-size: 8.5px; }
.cs-prof.n::before { content: "\\25C7"; opacity: .45; }

/* stat boxes and ability tiles */
.cs-duo, .cs-trio { display: grid; gap: 9px; }
.cs-duo { grid-template-columns: 1fr 1fr; }
.cs-trio { grid-template-columns: repeat(3, 1fr); }
.cs-stat b { display: block; font-size: 8px; letter-spacing: .12em; text-transform: uppercase;
  opacity: .8; font-weight: 700; }
.cs-stat .cs-big { display: block; color: #8a2b1d; font-family: 'Cinzel', serif;
  font-size: 19px; font-weight: 800; margin-top: 2px; line-height: 1.1; }
.cs-stat .cs-big.cs-mid { font-size: 13px; }
.cs-abilities { display: grid; grid-template-columns: repeat(3, 1fr); gap: 6px; }
.cs-ab { border-radius: 8px; padding: 7px 5px 8px; }
.cs-ab b { display: block; font-size: 8px; letter-spacing: .14em; font-weight: 700; }
.cs-ab .cs-score { display: block; font-family: 'Cinzel', serif; color: #33281a;
  font-size: 19px; font-weight: 800; line-height: 1.15; margin-top: 2px; }
.cs-ab .cs-mod { display: inline-block; margin-top: 4px; padding: 1px 8px; border-radius: 999px;
  font-size: 11px; font-weight: 700; background: #8a2b1d; color: #f6efdc; border: 1px solid #6d2012; }

/* prose, bonds, features list */
.cs-prose { font-size: 11.3px; line-height: 1.5; margin: 0; }
.cs-prose p { margin: 0 0 4px; }
.cs-tag { color: #8a2b1d; font-size: 8px; letter-spacing: .13em; text-transform: uppercase;
  font-weight: 700; display: inline-block; margin-right: 6px; }
.cs-bond { font-size: 11.3px; line-height: 1.5; padding: 3px 0; }
.cs-bond + .cs-bond { border-top: 1px solid #c7b893; }
.cs-feat { font-size: 10.8px; line-height: 1.4; padding: 2px 0; }
.cs-feat::before { content: "\\2726"; color: #8a2b1d; font-size: 8px; margin-right: 6px; }
.cs-note { font-size: 9.5px; font-style: italic; opacity: .8; margin-top: 4px; }

/* attacks, equipment, coin, death saves */
table.cs-atk { width: 100%; border-collapse: collapse; font-size: 11px; }
.cs-atk th { font-size: 8px; letter-spacing: .12em; text-transform: uppercase; text-align: left;
  opacity: .75; padding: 0 0 4px; font-weight: 700; color: #6d5c3d; }
.cs-atk td { padding: 2.5px 0; vertical-align: top; }
.cs-atk td:not(:first-child) { padding-left: 8px; }
.cs-atk .num { text-align: center; font-weight: 700; color: #8a2b1d; }
.cs-equip { margin: 0; padding: 0; list-style: none; font-size: 11px; line-height: 1.5; }
.cs-equip li { padding-left: 12px; position: relative; }
.cs-equip li::before { content: "\\2022"; position: absolute; left: 1px; }
.cs-coin { margin-top: 6px; padding-top: 5px; border-top: 1px solid #b3a482; font-size: 11px;
  font-weight: 700; letter-spacing: .03em; color: #4a3320; }
.cs-bubbles { display: flex; gap: 5px; align-items: center; font-size: 10.5px; }
.cs-bubbles i { width: 9px; height: 9px; border-radius: 50%; display: inline-block;
  border: 1.5px solid #8a2b1d; }
.cs-bubbles i.f { background: #8a2b1d; }
.cs-bubbles .sep { opacity: .55; margin: 0 6px; }

/* spellcasting page */
.sp-title { font-family: 'Cinzel', serif; font-weight: 700; color: #33281a; font-size: 16px;
  margin: 0 0 3px; }
.sp-sub { color: #8a2b1d; font-family: 'Cinzel', serif; font-weight: 600; font-size: 10px;
  letter-spacing: .14em; text-transform: uppercase; margin-bottom: 10px; }
.sp-stats { display: grid; grid-template-columns: repeat(5, 1fr); gap: 7px; }
.sp-notes { font-size: 10px; font-style: italic; margin: 8px 0 0; }
.slot-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(56px, 1fr));
  gap: 7px; margin-top: 9px; }
table.spelltable { width: 100%; border-collapse: collapse; font-size: 10.3px; margin-top: 4px; }
.spelltable th { font-family: 'Cinzel', serif; font-size: 8px; letter-spacing: .12em;
  text-transform: uppercase; color: #6d5c3d; border: 1px solid #b3a482;
  background: rgba(255,251,238,.7); padding: 4px 6px; text-align: left; }
.spelltable td { border: 1px solid #b3a482; padding: 3.5px 6px; vertical-align: top; }
.spelltable td.nm { font-weight: 700; }
.spelltable td.ctr { text-align: center; font-weight: 700; color: #8a2b1d; }
.spelltable tr.desc td { border-top: none; font-size: 9.3px; padding-top: 0; padding-bottom: 5px; }
.sp-group { margin-top: 12px; }
.sp-group .sp-h2 { font-family: 'Cinzel', serif; font-weight: 700; color: #6d5c3d;
  font-size: 10px; letter-spacing: .18em; text-transform: uppercase;
  border-bottom: 1px solid #b3a482; padding-bottom: 3px; margin-bottom: 2px; }
.sp-foot { font-size: 9px; font-style: italic; margin-top: 5px; }
.sp-none { font-style: italic; margin-top: 10px; }

/* details pages */
.detail-title { font-family: 'Cinzel', serif; font-weight: 700; color: #33281a; font-size: 16px;
  margin: 0 0 3px; }
.detail-sub { color: #8a2b1d; font-family: 'Cinzel', serif; font-weight: 600; font-size: 10px;
  letter-spacing: .14em; text-transform: uppercase; margin-bottom: 8px; }
.grp-h { font-family: 'Cinzel', serif; font-weight: 700; color: #6d5c3d; font-size: 10.5px;
  letter-spacing: .16em; text-transform: uppercase; margin: 13px 0 6px;
  border-bottom: 1.5px solid #8a7a58; padding-bottom: 3px; }
.feat { margin: 0 0 9px; }
.feat b.fn { font-size: 11.5px; color: #33281a; }
.feat .src { color: #8a2b1d; font-size: 8px; letter-spacing: .1em; text-transform: uppercase;
  font-weight: 700; margin-left: 8px; }
.feat .fbody { font-size: 10.6px; line-height: 1.45; margin-top: 2px; }
.feat .fbody p { margin: 0 0 4px; }
.feat .fbody .md-h { font-weight: 700; margin-top: 4px; }
.feat .fbody ul { margin: 2px 0 4px; padding-left: 16px; }
.feat .fbody table { border-collapse: collapse; font-size: 9.8px; margin: 4px 0; }
.feat .fbody th, .feat .fbody td { border: 1px solid #b3a482; padding: 2px 6px; text-align: left; }
.feat .gap { font-style: italic; opacity: .85; font-size: 10.3px; }
"""


# --------------------------------------------------------------- page 1 (form)

def _row(name: str, prof: bool, value) -> str:
    """Dotted-leader row: proficiency diamond, name, leader, crimson value."""
    mark = "y" if prof else "n"
    val = signed(value) if isinstance(value, int) else str(value)
    return (f'<div class="cs-row"><span class="cs-prof {mark}"></span>{esc(name)}'
            f'<span class="cs-leader"></span><span class="cs-val">{esc(val)}</span></div>')


def _ordinal(n: int) -> str:
    if 11 <= n % 100 <= 13:
        return f"{n}th"
    return f"{n}" + {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")


def _stat(label: str, value, mid=False) -> str:
    cls = "cs-big cs-mid" if mid else "cs-big"
    return f'<div class="cs-stat"><b>{esc(label)}</b><span class="{cls}">{esc(value)}</span></div>'


def header_html(meta: dict) -> str:
    klass = str(meta.get("class", "?")).strip()
    title = f"Level {meta.get('level', '?')} {klass.title() or '?'}"
    sub_name = meta.get("archetype") or meta.get("domain")
    if sub_name:
        label = f"{sub_name} Domain" if meta.get("domain") else str(sub_name)
        title += f" · {label.title()}"
    xp = f"{meta.get('xp', '?')} · {meta.get('status', 'active')}"
    boxes = [("Race", meta.get("race", "?")), ("Background", meta.get("background", "?")),
             ("Alignment", meta.get("alignment", "?")), ("Player", meta.get("player", "?")),
             ("XP / status", xp)]
    ids = "".join(f'<div class="cs-id"><b>{esc(k)}</b><span>{esc(v)}</span></div>'
                  for k, v in boxes)
    return (f'<h1 class="cs-name">{esc(meta.get("name", "?"))}</h1>'
            f'<div class="cs-sub">{esc(title)}</div>'
            f'<div class="cs-id-grid">{ids}</div><div class="cs-rule"></div>')


def abilities_column_html(meta: dict) -> str:
    prof = int(meta.get("proficiency_bonus", 0) or 0)
    prof_skills = {str(s).lower() for s in meta.get("skills") or []}
    prof_saves = {str(s).lower() for s in meta.get("saving_throws") or []}
    scores = meta.get("abilities", {})

    tiles = []
    for key in ABILITY_KEYS:
        try:
            score = int(scores.get(key, 0))
        except (TypeError, ValueError):
            score = 0
        tiles.append(f'<div class="cs-ab"><b>{key.upper()}</b>'
                     f'<span class="cs-score">{score}</span>'
                     f'<span class="cs-mod">{esc(signed(ability_mod(score)))}</span></div>')

    saves = "".join(_row(ABILITY_TITLES[key].split(" (")[0], key in prof_saves,
                         ability_mod(int(scores.get(key, 0) or 0)) + (prof if key in prof_saves else 0))
                    for key in ABILITY_KEYS)
    skills = "".join(_row(name, name.lower() in prof_skills,
                          ability_mod(int(scores.get(ab, 0) or 0)) + (prof if name.lower() in prof_skills else 0))
                     for name, ab in SKILLS)
    senses = meta.get("senses") or {}
    dv = senses.get("darkvision")
    sense_val = f"Darkvision {dv} ft" if dv else "—"
    langs = meta.get("languages") or []
    return "".join([
        f'<div class="cs-abilities">{"".join(tiles)}</div>',
        '<div class="cs-duo">',
        _stat("Inspiration", meta.get("inspiration") or "—"),
        _stat("Proficiency bonus", signed(prof)),
        '</div>',
        f'<div class="cs-panel"><div class="cs-h">Saving throws</div>{saves}</div>',
        f'<div class="cs-panel"><div class="cs-h">Skills</div>{skills}</div>',
        '<div class="cs-duo">',
        _stat("Passive perception", senses.get("passive_perception", "?")),
        _stat("Senses", sense_val, mid=True),
        '</div>',
        f'<div class="cs-panel"><div class="cs-h">Languages</div>'
        f'<div class="cs-row">{esc(", ".join(langs) if langs else "—")}</div></div>',
    ])


def combat_column_html(meta: dict) -> str:
    hp = meta.get("hp", {}) if isinstance(meta.get("hp"), dict) else {}
    hd = meta.get("hit_dice", {}) if isinstance(meta.get("hit_dice"), dict) else {}
    ds = meta.get("deathsaves", {}) if isinstance(meta.get("deathsaves"), dict) else {}
    try:
        init = signed(int(meta.get("initiative_mod", 0) or 0))
    except (TypeError, ValueError):
        init = "—"

    def bubbles(filled):
        try:
            filled = max(0, min(3, int(filled or 0)))
        except (TypeError, ValueError):
            filled = 0
        return "".join('<i class="f"></i>' if n < filled else "<i></i>" for n in range(3))

    try:
        succ, fail = int(ds.get("successes", 0) or 0), int(ds.get("failures", 0) or 0)
    except (TypeError, ValueError):
        succ = fail = 0
    hd_text = f"{hd.get('total', '?')} × {hd.get('die', '?')} — remaining: {hd.get('remaining', '?')}" \
        if hd else "—"

    attacks = [a for a in (meta.get("attacks") or []) if isinstance(a, dict)]
    if attacks:
        rows = "".join(
            f'<tr><td>{esc(a.get("name", "?"))}</td>'
            f'<td class="num">{esc(signed(a.get("bonus")) if isinstance(a.get("bonus"), int) else a.get("bonus", "?"))}</td>'
            f'<td>{esc(attack_notes(a))}</td></tr>' for a in attacks)
        atk = ('<table class="cs-atk"><tr><th>Name</th><th>Bonus</th>'
               '<th>Damage &amp; notes</th></tr>' + rows + "</table>")
    else:
        atk = '<div class="cs-note">No attacks recorded on this sheet.</div>'

    equip = "".join(f"<li>{md_inline(e)}</li>" for e in (meta.get("equipment") or []))
    coin = meta.get("coin") or {}
    coin_items = []
    if isinstance(coin, dict):
        order = ["pp", "gp", "sp", "cp"]
        coin_items = [f"{coin[k]} {k}" for k in order if coin.get(k)]
        coin_items += [f"{v} {k}" for k, v in coin.items() if k not in order and v]
    coin_html = f'<div class="cs-coin">{esc(" · ".join(coin_items))}</div>' if coin_items else ""

    return "".join([
        '<div class="cs-trio">',
        _stat("Armor class", meta.get("ac", "?")),
        _stat("Initiative", init),
        _stat("Speed", f"{meta.get('speed', '?')} ft", mid=True),
        '</div>',
        '<div class="cs-duo">',
        _stat("Hit points", f"{hp.get('current', '?')}/{hp.get('max', '?')}" if hp else "?"),
        _stat("Temp hit points", f"+{hp.get('temp', 0)}" if hp.get("temp") else "—"),
        '</div>',
        '<div class="cs-panel"><div class="cs-h">Hit dice &amp; death saves</div>',
        f'<div class="cs-row">Hit dice<span class="cs-leader"></span>'
        f'<span class="cs-val">{esc(hd_text)}</span></div>',
        '<div class="cs-row" style="margin-top:3px">Death saves</div>',
        f'<div class="cs-bubbles">successes {bubbles(succ)}'
        f'<span class="sep">·</span>failures {bubbles(fail)}</div></div>',
        f'<div class="cs-panel"><div class="cs-h">Attacks</div>{atk}</div>',
        f'<div class="cs-panel"><div class="cs-h">Equipment</div>'
        f'<ul class="cs-equip">{equip}</ul>{coin_html}</div>',
    ])


def traits_column_html(meta: dict, prose: dict, labels: list) -> str:
    out = []
    if prose.get("appearance"):
        out.append(f'<div class="cs-panel"><div class="cs-h">Appearance</div>'
                   f'<div class="cs-prose">{md_blocks(prose["appearance"])}</div></div>')
    if prose.get("personality & bonds"):
        rows = []
        for line in prose["personality & bonds"].splitlines():
            s = line.strip()
            if not s:
                continue
            m = re.match(r"^\*\*(.+?)\*\*\s*:?\s*(.*)$", s)
            if m:
                rows.append(f'<div class="cs-bond"><span class="cs-tag">{esc(m.group(1).strip())}</span>'
                            f"{md_inline(m.group(2))}</div>")
            else:
                rows.append(f'<div class="cs-bond">{md_inline(s)}</div>')
        out.append('<div class="cs-panel"><div class="cs-h">Personality &amp; bonds</div>'
                   + "".join(rows) + "</div>")
    if labels:
        feats = "".join(f'<div class="cs-feat">{esc(f)}</div>' for f in labels)
        out.append('<div class="cs-panel"><div class="cs-h">Features &amp; traits</div>'
                   f"{feats}<div class='cs-note'>full rule text follows on the details pages</div></div>")
    return "".join(out)


def page1_html(meta: dict, prose: dict, labels: list) -> str:
    return ('<section class="page">'
            + header_html(meta)
            + '<div class="cs-cols">'
            + f'<section class="cs-col">{abilities_column_html(meta)}</section>'
            + f'<section class="cs-col">{combat_column_html(meta)}</section>'
            + f'<section class="cs-col">{traits_column_html(meta, prose, labels)}</section>'
            + "</div></section>")


# --------------------------------------------------------------- spellcasting page

def spell_table_html(names: list, index: dict) -> tuple:
    """One spell group in the official columns, description line under each
    entry. Returns (html, unresolved_names)."""
    rows, unresolved = [], []
    for name in names:
        hit = resolve_spell(index, name)
        spell = parse_spell_file(hit[1]) if hit else None
        m = spell_meta_dict(spell) if spell else {}
        shown = hit[0] if hit else f"{name} *"   # hit[0]: the SRD display name
        if not hit:
            unresolved.append(name)
        rows.append(f'<tr><td class="nm">{esc(shown)}</td>'
                    f'<td class="ctr">{esc(m.get("casting_time", "—"))}</td>'
                    f'<td>{esc(m.get("range", "—"))}</td>'
                    f'<td>{esc(m.get("components", "—"))}</td>'
                    f'<td>{esc(m.get("duration", "—"))}</td></tr>')
        if spell and spell["description"]:
            rows.append(f'<tr class="desc"><td colspan="5">{md_blocks(spell["description"])}</td></tr>')
    table = ('<table class="spelltable"><tr><th>Name</th><th>Casting time</th>'
             '<th>Range</th><th>Components</th><th>Duration</th></tr>'
             + "".join(rows) + "</table>")
    if unresolved:
        table += ('<div class="sp-foot">* not resolved in the vendored SRD — '
                  "details on the sheet only</div>")
    return table, unresolved


def spells_page_html(meta: dict, lists: dict, index: dict, sub: dict = None) -> str:
    """Official-style spellcasting page(s). Empty string when the character
    has no spellcasting to show — a known caster with nothing recorded still
    gets the stat boxes plus an explicit 'not recorded' line, so the gap
    shows instead of the page silently missing."""
    klass = str(meta.get("class", "")).strip().lower()
    caster = klass in SPELL_ABILITY_BY_CLASS
    if not (lists["cantrips"] or lists["spells"] or lists["bonus_spells"]
            or lists["slots"] or caster):
        return ""
    ability = spellcasting_ability(meta)
    boxes = [("Spellcasting class", str(meta.get("class", "?")).title()),
             ("Spellcasting level", str(meta.get("level", "?"))),
             ("Spellcasting ability", ability or "?"),
             ("Spell save DC", lists["dc"] if lists["dc"] is not None else "—"),
             ("Spell attack bonus",
              signed(lists["attack"]) if isinstance(lists["attack"], int) else "—")]
    stats = "".join(f'<div class="cs-stat"><b>{esc(k)}</b>'
                    f'<span class="cs-big{" cs-mid" if k == "Spellcasting class" else ""}">{esc(v)}</span></div>'
                    for k, v in boxes)

    notes = []
    if lists["derived"]["slots"]:
        notes.append("spell slots derived from the class table — none recorded on the sheet")
    if lists["derived"]["dc"] or lists["derived"]["attack"]:
        notes.append("save DC / attack bonus derived from ability scores and proficiency — "
                     "not recorded on the sheet")
    if lists["feature_cantrips"]:
        notes.append("cantrip(s) granted by a feature: " + ", ".join(lists["feature_cantrips"]))
    notes_html = "".join(f'<p class="sp-notes">({md_inline(n)})</p>' for n in notes)

    if lists["slots"]:
        slot_items = sorted(lists["slots"].items(), key=lambda kv: int(kv[0]))
        slots = "".join(_stat(f"{_ordinal(int(lvl))}-level slots", f"{total} slots")
                         for lvl, total in slot_items)
        slots_html = f'<div class="slot-grid">{slots}</div>'
    else:
        slots_html = '<p class="sp-notes">(spell slots not recorded on this sheet)</p>'

    groups = []
    if lists["cantrips"]:
        t, _ = spell_table_html(lists["cantrips"], index)
        groups.append(f'<div class="sp-group"><div class="sp-h2">Cantrips</div>{t}</div>')
    if lists["spells"]:
        t, _ = spell_table_html(lists["spells"], index)
        groups.append('<div class="sp-group"><div class="sp-h2">Spells — prepared</div>' + t + "</div>")
    if lists["bonus_spells"]:
        heading = (sub or {}).get("heading")
        title = f"{heading} spells — always prepared" if heading \
            else "Bonus spells — always prepared"
        t, _ = spell_table_html(lists["bonus_spells"], index)
        groups.append(f'<div class="sp-group"><div class="sp-h2">{esc(title)}</div>{t}</div>')
    if not groups:
        groups = ['<div class="sp-none">— no spells recorded on this sheet —</div>']

    return ('<section class="page">'
            f'<h1 class="sp-title">Spellcasting</h1>'
            f'<div class="sp-sub">{esc("Spellcasting — " + ability if ability else "Spellcasting")}</div>'
            f'<div class="sp-stats">{stats}</div>{notes_html}{slots_html}'
            + "".join(groups) + "</section>")


# --------------------------------------------------------------- details pages

def details_page_html(groups: list) -> str:
    """Feature/ability detail pages: every feature grouped by origin with its
    full SRD rule text (or the explicit homebrew gap note)."""
    if not groups:
        return ""
    out = ['<section class="page"><h1 class="detail-title">Features &amp; abilities</h1>'
           '<div class="detail-sub">full rule text resolved at export time '
           "from the vendored SRD</div>"]
    for title, blocks in groups:
        out.append(f'<div class="grp-h">{esc(title)}</div>')
        for label, detail, source in blocks:
            if detail:
                body = f'<div class="fbody">{md_blocks(detail)}</div>'
            else:
                body = ('<div class="gap">(not in the vendored SRD — '
                        "homebrew/table content)</div>")
            out.append(f'<div class="feat"><b class="fn">{esc(label)}</b>'
                       f'<span class="src">{esc(source)}</span>{body}</div>')
    out.append("</section>")
    return "".join(out)


# --------------------------------------------------------------- document

def build_html(meta: dict, prose: dict, labels: list, groups: list,
               lists: dict, index: dict, sub: dict = None) -> str:
    """The complete sheet document: form page, spellcasting page (casters),
    details pages — classic parchment."""
    pages = [page1_html(meta, prose, labels)]
    spells = spells_page_html(meta, lists, index, sub)
    if spells:
        pages.append(spells)
    details = details_page_html(groups)
    if details:
        pages.append(details)
    title = f"{meta.get('name', 'Character')} — character sheet"
    return ("<!DOCTYPE html>\n<html lang=\"en\">\n<head>\n<meta charset=\"utf-8\">\n"
            f"<title>{esc(title)}</title>\n<style>{SHEET_CSS}</style>\n</head>\n<body>\n"
            + "\n".join(pages) + "\n</body>\n</html>\n")


def build_sheet_html(meta, body) -> tuple:
    """(html, warnings): the complete sheet document from the ledger data,
    with all SRD resolution and derivation applied. The warnings are the
    underivable gaps (a player's unrecorded spell choice etc.) — the caller
    prints them to stderr so they surface, never silently disappear."""
    index = load_rules_index()
    prog = class_progression(meta)
    sub = subclass_data(meta, prog)
    groups = collect_features(meta, index, prog, sub)
    labels = [block[0] for _, blocks in groups for block in blocks]
    lists = spell_list(meta, index, prog, sub)
    prose = prose_sections(body)
    return build_html(meta, prose, labels, groups, lists, index, sub), lists["warnings"]


def render(meta, body, out_path: Path) -> int:
    """Build the sheet HTML from the ledger data + vendored SRD and render it
    to an A4 PDF with WeasyPrint. Returns the page count."""
    if WP_HTML is None:
        raise RuntimeError("weasyprint is not available — render() needs the "
                           "optional pdf-character-sheets feature (/setup)")
    doc_html, warnings = build_sheet_html(meta, body)
    for w in warnings:
        print(f"warning: {w}", file=sys.stderr)

    document = WP_HTML(string=doc_html, base_url=str(Path(__file__).resolve().parent)).render()
    document.write_pdf(str(out_path))
    return len(document.pages)


# --------------------------------------------------------------- cli

def main() -> int:
    args = sys.argv[1:]
    if not args or len(args) > 2:
        print("usage: .venv/bin/python scripts/export-character-sheet.py "
              "<character-slug> [campaign-slug]", file=sys.stderr)
        return 1
    slug, camp = args[0], (args[1] if len(args) > 2 else _ledger.active_campaign())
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
    if WP_HTML is None:
        print("error: weasyprint is not installed — PDF export is an optional feature; "
              "bootstrap it with the /setup skill (it pip-installs weasyprint into .venv/; "
              "the system also needs the Pango library)", file=sys.stderr)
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
    pages = render(meta, body, out)
    print(f"wrote {out} ({pages} pages, A4 portrait)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
