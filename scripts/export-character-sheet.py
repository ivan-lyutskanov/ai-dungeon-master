#!/usr/bin/env python3
"""export-character-sheet.py — player-facing PDF character sheet (#19).

Renders a character's ledger data (all frontmatter stats + the Appearance and
Personality & bonds prose) as an A4 portrait PDF the host can send to friends.
DM-facing sections are never rendered — the only prose sections included are
Appearance and Personality & bonds; anything else in the body (e.g. "Notes
for the DM") stays in the ledger. Dead/retired characters export fine: status
is shown on the sheet.

Play-facing detail sections (host request 2026-12-06):

- **Spells & cantrips** — every cantrip and spell on the sheet is rendered
  with its full detail block (school/level, casting time, range, components,
  duration, description), resolved AT RUN TIME from the vendored SRD via
  `rules/index/` (same resolution as rules-lookup.py, PHB aliases included).
  No WotC text is hardcoded in this script — it reads `rules/` live, so a
  re-vendor updates the sheets. Accepts both sheet shapes: the `spells:` dict
  (dc/attack/slots/cantrips/spells...) and flat `cantrips:` / `spells_prepared:`
  keys.
- **Features & abilities** — every frontmatter feature is rendered with its
  SRD detail text: class features from `rules/srd-5.1/Classes/<Class>/`,
  background features from `rules/srd-5.1/Backgrounds/`, race traits from
  `rules/srd-5.1/Races/`. A `cantrip: <name>` inside a feature string resolves
  as a spell detail (e.g. "high elf cantrip: light"). Anything not found in
  the vendored SRD is rendered as the raw sheet text plus an explicit
  "(not in the vendored SRD — homebrew/table content)" note: gaps surface,
  never silently disappear.

Multi-page output is intentional: the sheet grows to fit the detail sections
(auto page breaks; one section never splits mid-block). SRD-cited text stays
inside the generated PDF (a gitignored derived artifact) — this script copies
nothing into the repo.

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
PROSE_SECTIONS = ("appearance", "personality & bonds")
PAGE_W, MARGIN = 210.0, 12.0
USABLE = PAGE_W - 2 * MARGIN  # 186mm
DETAIL_SIZE = 8.5             # spell/feature detail body font
DETAIL_H = 3.8                # detail body line height (mm)

# Sheet spelllists: flat keys (cantrips / spells_prepared) or the `spells:` dict.
CANTRIP_KEYS = ("cantrips",)
SPELL_KEYS = ("spells_prepared", "spells")

# Sheet-word -> SRD-heading variants (e.g. sheet says "elven", SRD says "Elf").
FEATURE_VARIANTS = {"elven weapon training": "elf weapon training"}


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
    """Body of the first '###...'/'####...' heading whose normalized text
    matches (exact first, then suffix), until the next '#' heading of any
    level. Returns None when no heading matches."""
    lines = text.splitlines()
    target = _norm(heading_norm)
    exact = suffix = None
    for i, line in enumerate(lines):
        m = re.match(r"^#{3,4}\s+(.+?)\s*$", line)
        if not m:
            continue
        head = _norm(m.group(1))
        if head == target:
            exact = i
            break
        if suffix is None and (head.endswith(target) or target.endswith(head)):
            suffix = i
    start = exact if exact is not None else suffix
    if start is None:
        return None
    body = []
    for line in lines[start + 1:]:
        if re.match(r"^#{2,4}\s", line):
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
    """One spell parsed file -> the detail text rendered under its name."""
    parts = []
    if spell["level_line"]:
        parts.append(spell["level_line"])
    if spell["meta"]:
        parts.append(" · ".join(f"{k}: {v}" for k, v in spell["meta"]))
    if spell["description"]:
        parts.append(spell["description"])
    return "\n\n".join(parts)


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


def prose_sections(body: str) -> list:
    """[(display title, text)] for the player-facing sections only — DM notes excluded."""
    sections = body_sections(body)
    out = []
    for title in PROSE_SECTIONS:
        text = sections.get(title)
        if text:
            out.append((title.title().replace("Bonds", "bonds"), latin(text)))
    return out


def attack_notes(atk: dict) -> str:
    """'1d8+3 bludgeoning · versatile 1d10+3' — everything past name/bonus."""
    parts = [str(atk.get("damage", "?"))]
    for k, v in atk.items():
        if k not in ("name", "bonus", "damage") and v not in (None, "", 0, False):
            parts.append(f"{k} {v}")
    return " · ".join(parts)


# --------------------------------------------------------------- pdf building

def heading(pdf, title):
    pdf.ln(1.5)
    pdf.set_font("Helvetica", "B", 10)
    pdf.cell(0, 5, title.upper(), new_x="LMARGIN", new_y="NEXT")
    pdf.set_line_width(0.25)
    pdf.line(MARGIN, pdf.get_y(), PAGE_W - MARGIN, pdf.get_y())
    pdf.ln(1.2)


def subheading(pdf, title):
    pdf.ln(0.6)
    pdf.set_font("Helvetica", "BI", 9.5)
    pdf.cell(0, 4.6, title, new_x="LMARGIN", new_y="NEXT")
    pdf.ln(0.4)


def line(pdf, text, size=9, bold=False, h=4.6):
    pdf.set_font("Helvetica", "B" if bold else "", size)
    pdf.cell(0, h, text, new_x="LMARGIN", new_y="NEXT")


def stat_box(pdf, label, value, x, y, w, h=15, value_size=11):
    """Bordered label-over-value box at explicit (x, y); cursor untouched by caller's row."""
    pdf.rect(x, y, w, h)
    pdf.set_font("Helvetica", "", 9)
    pdf.set_xy(x, y + 0.8)
    pdf.cell(w, 4, label, align="C", new_x="LEFT", new_y="NEXT")
    pdf.set_font("Helvetica", "B", value_size)
    pdf.set_xy(x, y + 4.8)
    pdf.cell(w, h - 4.8, value, align="C", new_x="LEFT", new_y="TOP")
    pdf.set_xy(x, y)  # leave the cursor where the row started


def attacks_table(pdf, attacks):
    widths, heads = (62, 22, USABLE - 84), ("NAME", "BONUS", "DAMAGE / NOTES")
    pdf.set_font("Helvetica", "B", 9)
    for w, head in zip(widths, heads):
        pdf.cell(w, 5.4, f" {head}" if head != "BONUS" else head, border=1,
                 align="C" if head == "BONUS" else "L",
                 new_x="RIGHT" if head != "DAMAGE / NOTES" else "LMARGIN",
                 new_y="NEXT" if head == "DAMAGE / NOTES" else "TOP")
    pdf.set_font("Helvetica", "", 9)
    for atk in (a for a in attacks if isinstance(a, dict)):
        bonus = atk.get("bonus", "")
        bonus = signed(bonus) if isinstance(bonus, int) else str(bonus)
        name = str(atk.get("name", "?"))
        notes = attack_notes(atk)
        # clip long cells to the column width (single-line table, phone-readable)
        pdf.set_font("Helvetica", "", 9)
        while pdf.get_string_width(name) > widths[0] - 4:
            name = name[:-4] + "..."
        while pdf.get_string_width(notes) > widths[2] - 4:
            notes = notes[:-4] + "..."
        pdf.cell(widths[0], 5.4, f" {name}", border=1, new_x="RIGHT", new_y="TOP")
        pdf.cell(widths[1], 5.4, bonus, border=1, align="C", new_x="RIGHT", new_y="TOP")
        pdf.cell(widths[2], 5.4, f" {notes}", border=1, new_x="LMARGIN", new_y="NEXT")


def detail_block(pdf, name: str, label_note: str, detail: str, source: str):
    """One spell/feature detail: bold name line, indented detail body,
    right-aligned source tag. Detail None -> honest not-in-SRD note."""
    pdf.set_font("Helvetica", "B", 9.5)
    name_line = f"{name}" + (f" ({label_note})" if label_note else "")
    pdf.cell(0, 4.6, name_line, new_x="LMARGIN", new_y="NEXT")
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


def spell_list(meta: dict) -> dict:
    """{'cantrips': [...], 'spells': [...], 'statline': str|None} from either
    sheet shape (flat keys or the `spells:` dict)."""
    out = {"cantrips": [], "spells": [], "statline": None}
    spells = meta.get("spells")
    if isinstance(spells, dict):
        out["cantrips"] = [str(s) for s in spells.get("cantrips") or []]
        out["spells"] = [str(s) for s in spells.get("spells") or []
                         ] + [str(s) for s in spells.get("prepared") or []]
        slots = spells.get("slots") or {}
        slot_s = " · ".join(f"lvl {k} ×{v}" for k, v in slots.items()) if slots else "—"
        atk = spells.get("attack")
        out["statline"] = (f"DC {spells.get('dc', '—')} · spell attack "
                           f"{signed(atk) if isinstance(atk, int) else atk or '—'}"
                           f" · slots: {slot_s}")
    else:
        for key in CANTRIP_KEYS:
            out["cantrips"] += [str(s) for s in meta.get(key) or []]
        for key in SPELL_KEYS:
            out["spells"] += [str(s) for s in meta.get(key) or []]
    # de-dup, preserve order
    for key in ("cantrips", "spells"):
        seen, uniq = set(), []
        for s in out[key]:
            if s.lower() not in seen:
                seen.add(s.lower())
                uniq.append(s)
        out[key] = uniq
    return out


def render(meta, body, out_path: Path) -> int:
    index = load_rules_index()
    pdf = FPDF(orientation="P", unit="mm", format="A4")
    pdf.core_fonts_encoding = "cp1252"  # core fonts: cover — ’ “ ” etc., latin() covers the rest
    pdf.set_margins(MARGIN, MARGIN, MARGIN)
    pdf.set_auto_page_break(True, margin=10)
    pdf.set_text_color(0, 0, 0)
    pdf.set_draw_color(0, 0, 0)
    pdf.add_page()
    pdf.set_line_width(0.2)
    pdf.set_title(f"{meta.get('name', 'Character')} — character sheet")

    # header: name + identity line + xp/status line, thin rule under
    pdf.set_font("Helvetica", "B", 17)
    pdf.cell(0, 9, latin(meta.get("name", "?")), new_x="LMARGIN", new_y="NEXT")
    klass = str(meta.get("class", "?"))
    if meta.get("archetype") or meta.get("domain"):
        klass += f" ({meta.get('archetype') or meta.get('domain')})"
    sub = " · ".join(str(x) for x in (meta.get("race"), klass, f"level {meta.get('level', '?')}",
                                      meta.get("background"), meta.get("alignment")) if x)
    line(pdf, sub, size=9.5)
    line(pdf, f"Status: {meta.get('status', '?')} · XP {meta.get('xp', '?')}", size=9)
    pdf.ln(0.8)
    pdf.set_line_width(0.35)
    pdf.line(MARGIN, pdf.get_y(), PAGE_W - MARGIN, pdf.get_y())
    pdf.set_line_width(0.2)
    pdf.ln(2)

    # six-ability block
    gap, w, h = 1.0, (USABLE - 5) / 6, 18
    y0 = pdf.get_y()
    for i, key in enumerate(ABILITY_KEYS):
        score = int(meta.get("abilities", {}).get(key, 0))
        stat_box(pdf, key.upper(), str(score), MARGIN + i * (w + gap), y0, w, h,
                 value_size=13)
    pdf.set_xy(MARGIN, y0 + h)
    pdf.set_font("Helvetica", "", 9)
    pdf.cell(0, 4, "modifiers: " + "  ".join(
        f"{k.upper()} {signed(ability_mod(meta.get('abilities', {}).get(k, 0)))}"
        for k in ABILITY_KEYS), new_x="LMARGIN", new_y="NEXT")
    pdf.ln(1.5)

    # combat stats block
    hp = meta.get("hp", {}) if isinstance(meta.get("hp"), dict) else {}
    hp_v = f"{hp.get('current', '?')}/{hp.get('max', '?')}"
    if hp.get("temp"):
        hp_v += f" (+{hp['temp']})"
    hd = meta.get("hit_dice", {}) if isinstance(meta.get("hit_dice"), dict) else {}
    ds = meta.get("deathsaves", {}) if isinstance(meta.get("deathsaves"), dict) else {}
    boxes = [("AC", meta.get("ac", "?")), ("HP", hp_v),
             ("SPEED", meta.get("speed", "?")),
             ("INIT", signed(meta["initiative_mod"]) if "initiative_mod" in meta else "?"),
             ("PROF", signed(meta["proficiency_bonus"]) if "proficiency_bonus" in meta else "?"),
             ("HIT DICE", f"{hd.get('remaining', '?')}/{hd.get('total', '?')} {hd.get('die', '')}".strip()),
             ("DEATH SAVES", f"{ds.get('successes', '?')} ok / {ds.get('failures', '?')} fail")]
    gap, w, h = 1.0, (USABLE - 6) / 7, 13
    y0 = pdf.get_y()
    for i, (label, value) in enumerate(boxes):
        stat_box(pdf, label, latin(str(value)), MARGIN + i * (w + gap), y0, w, h,
                 value_size=10)
    conds = meta.get("conditions") or []
    pdf.set_xy(MARGIN, y0 + h)
    line(pdf, "Conditions: " + (", ".join(str(c) for c in conds) if conds else "none"))
    pdf.ln(1.5)

    # attacks table
    heading(pdf, "Attacks")
    attacks_table(pdf, meta.get("attacks") or [])
    pdf.ln(1.5)

    # spells & cantrips — every entry with its full SRD detail block
    lists = spell_list(meta)
    if lists["cantrips"] or lists["spells"]:
        heading(pdf, "Spells & cantrips")
        if lists["statline"]:
            line(pdf, latin(lists["statline"]))
            pdf.ln(0.6)
        if lists["cantrips"]:
            subheading(pdf, "Cantrips")
            for s in lists["cantrips"]:
                hit = resolve_spell(index, s)
                if hit:
                    detail_block(pdf, hit[0], "cantrip",
                                 _format_spell(parse_spell_file(hit[1])),
                                 "SRD: " + str(hit[1].relative_to(RULES / "srd-5.1")))
                else:
                    detail_block(pdf, s, "", None,
                                 "not resolved in the vendored SRD")
        if lists["spells"]:
            subheading(pdf, "Spells")
            for s in lists["spells"]:
                hit = resolve_spell(index, s)
                if hit:
                    detail_block(pdf, hit[0], "",
                                 _format_spell(parse_spell_file(hit[1])),
                                 "SRD: " + str(hit[1].relative_to(RULES / "srd-5.1")))
                else:
                    detail_block(pdf, s, "", None,
                                 "not resolved in the vendored SRD")
        pdf.ln(1)

    # features & abilities — every entry with its SRD detail block
    feats = meta.get("features") or []
    if feats:
        heading(pdf, "Features & abilities")
        for f in feats:
            label, detail, source = feature_detail(str(f), meta, index)
            detail_block(pdf, latin(label), "", detail, source)
        pdf.ln(1)

    # saving throws / skills / senses
    heading(pdf, "Proficiencies & senses")
    saves = meta.get("saving_throws") or []
    line(pdf, "Saving throws: " + (", ".join(str(s).upper() for s in saves) if saves else "—"))
    skills = meta.get("skills") or []
    line(pdf, "Skills: " + (", ".join(str(s) for s in skills) if skills else "—"))
    senses = meta.get("senses") or {}
    if isinstance(senses, dict):
        line(pdf, "Senses: " + (", ".join(f"{k.replace('_', ' ')} {v}"
                                          for k, v in senses.items()) or "—"))
    pdf.ln(1.5)

    # equipment + coin
    heading(pdf, "Equipment & coin")
    equip = meta.get("equipment") or []
    line(pdf, ", ".join(str(e) for e in equip) if equip else "—")
    coin = meta.get("coin") or {}
    if isinstance(coin, dict) and coin:
        order = ["pp", "gp", "sp", "cp"]
        items = [f"{coin[k]} {k}" for k in order if coin.get(k)]
        items += [f"{v} {k}" for k, v in coin.items() if k not in order and v]
        line(pdf, "Coin: " + " · ".join(items))
    pdf.ln(1.5)

    # player-facing prose only — "Notes for the DM" and other DM sections never render
    for title, text in prose_sections(body):
        heading(pdf, title)
        pdf.set_font("Helvetica", "", 9)
        # fpdf2 markdown knows __bold__-style emphasis, not single-asterisk italics
        text = re.sub(r"(?<!\*)\*(?!\*)([^*\n]+)\*(?!\*)", r"__\1__", text)
        pdf.multi_cell(0, 4.6, text, markdown=True)
        pdf.ln(1)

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
