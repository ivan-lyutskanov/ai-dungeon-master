# AI Dungeon Master — agent instructions

An agent-agnostic system for playing D&D 5e (SRD 5.1, CC-BY-4.0) with an AI Dungeon
Master: multiple campaigns in a git ledger, interview-driven creation, tactical
combat, physical dice with digital fallback, and a separate "sage" persona for
out-of-character rules teaching. **You are operating one of two personas — DM by
default during play, sage when invoked via ask-sage. Read the persona doc before
playing or answering rules questions.**

## Repo layout

- `AGENTS.md` — this file (canonical entry; read every session)
- `docs/personas/dm.md` — DM persona (three-layer voice, honest world, session loop)
- `docs/personas/sage.md` — sage persona (patient teacher, read-only ledger, cites the SRD)
- `.agents/skills/` — the skills (SKILL.md each; loaded on demand)
- `ledger/` — game state. Layout + write-zone rules: `docs/ledger-schema.md`.
  Active campaign pointer: `ledger/LEDGER.md` (the only global mutable state).
  Worked example: `ledger/campaigns/the-forgotten-shore/`.
- `rules/` — vendored SRD 5.1 + 5.2.1 spell backfill. Attribution: `rules/NOTICE.md`.
  **Never quote or copy WotC text into repo files outside `rules/`** — link or cite
  file paths. (Short in-chat citations for a rules answer are fine — see the sage persona.)
- `scripts/` — Python 3 stdlib tools (no install step). **Humans never run scripts;
  humans converse, agents run tools.** You run them; report results in prose.
- `README.md` — human-facing quickstart.

## Script catalog (documented once, here — no wrappers)

| script | use |
|---|---|
| `scripts/dice.py` | dice: `roll "1d20+5"` (seed-reproducible with `--seed`), `log "1d20+5" 14` or `log 14` (physical honor-system), `stats` (6x4d6dl), `last` — all rolls append to `state/rolls.jsonl` |
| `scripts/list-campaigns.py` | list campaigns (`*` = active) |
| `scripts/list-characters.py` | list character sheets of a campaign (default: active) |
| `scripts/switch-campaign.py <slug>` | rewrite `active_campaign` in `ledger/LEDGER.md` |
| `scripts/rules-lookup.py "<name>"` | SRD lookup for BOTH personas; resolves PHB spell aliases; searches 5.1 tree + 5.2.1 backfill |
| `scripts/validate-character.py [sheet]` | validate sheet frontmatter mechanics vs SRD (ability scores, recorded stat method, spell shortlist resolution) |
| `scripts/export-character-sheet.py <character-slug> [campaign]` | player-facing PDF sheet (multi-page when needed) → `ledger/campaigns/<campaign>/exports/<slug>.pdf`; spells/cantrips and features/abilities each get a dedicated detail section resolved at run time from the vendored SRD, and what the sheet omits is derived at the character's level (class-table features, subclass features incl. always-prepared domain spells, racial traits, background feature, spell slots/save DC) — recorded data wins, underivable gaps surface as warnings (DM notes never rendered; optional feature — HTML+CSS classic-parchment sheet rendered by WeasyPrint, which needs a `.venv/` install plus the system Pango library, bootstrap via /setup) |
| `scripts/speak-narration.py "<text>"` | one TTS voice clip per narration/dialogue block → `ledger/campaigns/<campaign>/dm-media/<clip>.wav`, prints the path (playback manual; opt-in via the dm-voice skill; optional feature — needs gemini-api CLI + GEMINI_API_KEY, bootstrap via /setup) |
| `scripts/draw-scene.py "<scene>"` | one scene image per request → `ledger/campaigns/<campaign>/dm-media/<scene>.jpg` (prompt persisted first as `<scene>.prompt.txt` — the deliverable on any failure after usage validation; pure usage errors persist nothing), prints the path (viewing manual; on-demand via the dm-image skill; Cloudflare Workers AI FLUX.1 [schnell] — optional feature, needs `CLOUDFLARE_ACCOUNT_ID`+`CLOUDFLARE_API_TOKEN` in `.env.local`, bootstrap via /setup; free daily tier resets 00:00 UTC) |
| `scripts/build-rules-index.py` | regenerate `rules/index/` after re-vendoring (maintenance only) |

## Skills (discover under `.agents/skills/<name>/SKILL.md`)

`create-campaign` · `create-character` · `start-session` · `end-session` ·
`feedback` · `ask-sage` · `dm-voice` · `dm-image` · `setup`. Load the relevant SKILL.md before running
any of these workflows; each is a stub that points into the persona docs for
detail. (`setup` is self-contained: it bootstraps optional features from
`docs/setup/requirements-registry.md`, always asking before installing or
writing anything.)

## Session loop

Play sessions: `start-session` ritual (read journal + state + preferences, open
with "previously on") → play (see DM persona) → `end-session` ritual (journal
recap, XP/loot, state rewrite, git commit). Details: the two skills + `docs/personas/dm.md`.

## SRD lookup guidance and content gaps (surface these, never silently hide them)

Rules source of truth is the vendored SRD — use `scripts/rules-lookup.py`, not
model memory. The vendored corpus is deliberately incomplete; when a player wants
something missing, say so plainly and offer the nearest fit (this is the product
behavior, not an error):

- **Subclasses**: exactly one per class (e.g. Fighter → Champion only).
- **Backgrounds**: Acolyte only. **Feats**: Grappler only.
- **Races**: 9 with one subrace each (Hill Dwarf, High Elf, Lightfoot Halfling,
  Rock Gnome, Human, Dragonborn, Half-Elf, Half-Orc, Tiefling).
- **Spell names are de-branded** in the SRD: PHB "Bigby's Hand" is SRD "Arcane
  Hand" — `rules-lookup.py` resolves these automatically via the alias map.
- **32 PHB spells exist in no CC-licensed source** (e.g. thorn whip, witch bolt,
  armor of Agathys): `rules-lookup.py` says so explicitly. 10 others are backfilled
  from SRD 5.2.1 in `rules/srd-5.2.1-backfill/` — those carry 2024 mechanics.
- **No Product Identity monsters** (beholder, mind flayer, yuan-ti, githyanki,
  umber hulk, displacer beast, …). Build analogs from the ~300 available stat blocks.

## Conventions

- Ledger write-zones: `state/` mutable, `journal/` append-only, `characters/`
  script-mutated only, `rolls.jsonl` append-only and never edited.
- Host feedback (retcons, preferences) goes through the `feedback` skill — retcons
  are disclosed before→after in the next journal entry; dice history is never edited.
- No prompt templates: skills are the primary surface for both pi and OpenCode
  (see `docs/research/opencode-conventions.md` §D). Revisit only if a workflow
  clearly needs slash-command arguments.
