---
name: create-character
description: Run the concept-first character-creation interview for one player, validate the sheet, and add it to the active campaign. Use when a player joins or makes a new character.
---

# create-character (stub)

Concept first, mechanics second (decision #7). Write the sheet to
`ledger/campaigns/<active>/characters/<slug>.md` (schema:
`docs/ledger-schema.md`), then validate.

## Interview (per player)

1. **Concept prompt** — "who do you imagine?" DM maps the idea to 2–3 SRD
   options; nearest-fit is fine (SRD-only v1). Teach-in-place always — no
   beginner mode (the sage owns deeper teaching).
2. **Stat method, per character** — standard array / point-buy / 4d6-drop-lowest
   (`scripts/dice.py stats` for the rolls). **Record the method** in the sheet
   frontmatter (`abilities_method`) — `scripts/validate-character.py` checks it.
3. **Standard starting kit** — no shopping session; gear from the class table.
4. **Spellcasters** — DM-curated spell shortlists only (never dump the full
   SRD list); resolve names through `scripts/rules-lookup.py` (alias-aware,
   e.g. Tasha's Hideous Laughter → Hideous Laughter).
5. **Backstory: 3 prompts max** — origin, motive, one stealable hook (a thing
   the DM can weaponize later).
6. **Party fit** — soft nudges against the Campaign Brief; the player decides.

## Output & gates

- Sheet frontmatter = machine facts; prose soul below the frontmatter.
- Run `scripts/validate-character.py <sheet>` — it must pass (FAILs block;
  WARNs get surfaced to the player, e.g. soldier background isn't in the SRD).
- Sheet is thereafter script-mutated only.
