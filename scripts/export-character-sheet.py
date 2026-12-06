#!/usr/bin/env python3
"""export-character-sheet.py — one-page player-facing PDF character sheet (#19).

Renders a character's ledger data (all frontmatter stats + the Appearance and
Personality & bonds prose) as a single-page A4 portrait PDF the host can send
to friends. DM-facing sections are never rendered — the only prose sections
included are Appearance and Personality & bonds; anything else in the body
(e.g. "Notes for the DM") stays in the ledger. Dead/retired characters export
fine: status is shown on the sheet.

Optional feature: needs fpdf2 in .venv/ (bootstrap with the /setup skill,
requirements registry id `pdf-character-sheets`). The game is fully playable
without it. Run with the project venv python:  .venv/bin/python scripts/...

Usage:  <venv-python> scripts/export-character-sheet.py <character-slug> [campaign-slug]
        (.venv/bin/python on Linux/macOS, .venv/Scripts/python on Windows)

Output: ledger/campaigns/<campaign>/exports/<character-slug>.pdf (overwritten
on re-export; gitignored derived snapshot). Saved locally only — delivery is
the host's business.

Exit codes: 0 = PDF written (exactly 1 page), 1 = error or overflow.
"""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _ledger  # noqa: E402

try:
    from fpdf import FPDF
except ImportError:
    FPDF = None

ABILITY_KEYS = ["str", "dex", "con", "int", "wis", "cha"]
PROSE_SECTIONS = ("appearance", "personality & bonds")
PAGE_W, MARGIN = 210.0, 12.0
USABLE = PAGE_W - 2 * MARGIN  # 186mm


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


def render(meta, body, out_path: Path) -> int:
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

    # spells (spellcasters only — plain frontmatter stat block)
    spells = meta.get("spells")
    if isinstance(spells, dict):
        heading(pdf, "Spells")
        slots = spells.get("slots") or {}
        slot_s = " · ".join(f"lvl {k} ×{v}" for k, v in slots.items()) if slots else "—"
        atk = spells.get("attack")
        line(pdf, f"DC {spells.get('dc', '—')} · spell attack "
                  f"{signed(atk) if isinstance(atk, int) else atk or '—'} · slots: {slot_s}")
        for group, label in (("prepared", "Prepared"), ("cantrips", "Cantrips")):
            known = spells.get(group)
            if known:
                line(pdf, f"{label}: " + ", ".join(str(s) for s in known))
        pdf.ln(1.5)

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

    # features
    heading(pdf, "Features")
    feats = meta.get("features") or []
    for f in feats:
        line(pdf, f"- {f}")
    if not feats:
        line(pdf, "—")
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
    print(f"wrote {out} ({pages} page, A4 portrait)")
    if pages != 1:
        print(f"warning: sheet overflowed to {pages} pages — expected exactly 1",
              file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
