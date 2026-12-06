# Ledger Schema (PROTOTYPE — ticket #4)

Design notes for the git ledger. Throwaway prototype: sample files under `ledger/`
illustrate a fictional campaign, **The Forgotten Shore**.

## Layout

```
ledger/
├── LEDGER.md                     # active-campaign pointer (the ONLY global mutable state)
├── preferences/
│   └── global.md                 # host preferences for ALL campaigns
└── campaigns/
    └── <campaign-slug>/
        ├── campaign.md           # frontmatter = machine facts; prose = pitch/synopsis
        ├── preferences/
        │   └── campaign.md       # host preferences for this campaign
        ├── characters/
        │   └── <char-slug>.md    # full sheet: frontmatter stats + prose soul
        ├── state/                # MUTABLE current state — rewritten constantly
        │   ├── session.md        # where the story stands right now
        │   ├── combat.md         # combat tracker + ASCII battlemap (inert when not fighting)
        │   ├── quests.md         # open/completed quest threads
        │   ├── npcs.md           # living NPC relationship/status tracker
        │   └── rolls.jsonl       # append-only dice log (physical + digital)
        ├── journal/              # APPEND-ONLY session recaps (DM memory)
        │   ├── session-001.md
        │   └── ...
        └── dm-media/             # gitignored generated media (clips, images)
                                  # written by media scripts; persists until
                                  # the host cleans it manually
```

## Key design decisions embedded here

1. **Discovery by directory scan, no duplicate indexes.** `list-campaigns` scans
   `ledger/campaigns/*/campaign.md` frontmatter; `list-characters` scans
   `characters/*.md`. Only `LEDGER.md` holds a pointer (the *active* campaign);
   nothing else is denormalized, so files can't drift out of sync.
2. **switch-campaign = rewrite one line** (`active_campaign` in `LEDGER.md`).
   Campaigns are fully isolated directories; multiple can be `active`-adjacent —
   only one is *current* for session commands.
3. **Three write-zones with different disciplines:**
   - `state/` — mutable snapshot; the DM rewrites it freely; git history is the undo.
   - `journal/` — append-only; never edited, so the DM's memory is trustworthy.
   - `characters/` — mutated by scripts only (HP, XP, inventory deltas), so sheets stay valid.
   - `dm-media/` — gitignored script output only (`speak-narration.py` clips,
     `draw-scene.py` images); nothing else reads or writes it; the host cleans
     it manually. Optional-feature territory: absent in a plain terminal-only game.
4. **rolls.jsonl is append-only JSONL** — one JSON object per roll, trivially parsed
   by scripts, greppable by humans, and an audit trail for the honor system.
5. **Frontmatter fields are snake_case with flat scalars or small maps**; lists of
   complex objects (attacks, spells) use nested YAML. Parsers: Python stdlib
   (no yaml module? — it exists in most distros; fallback: a tiny frontmatter
   parser script shipped in `scripts/`).
6. **Retcons** (host feedback) append a `## Retcons` entry to the affected journal
   file's *new* session entry — journal files themselves are never mutated.

## Open questions for the human

- Is `state/session.md` (prose + frontmatter) the right "current scene" surface,
  or should the DM's session-start context be assembled purely by scripts?
- Character sheet: are the frontmatter fields the right set for v1 (see sample)?
- Do we want per-character `rolls` attribution in the JSONL (currently `who` field)?
