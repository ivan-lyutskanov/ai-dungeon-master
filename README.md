# AI Dungeon Master

Agent-agnostic D&D 5e (SRD 5.1, CC-BY-4.0) with an AI Dungeon Master. Multiple
campaigns and characters tracked in a git ledger; interview-driven campaign &
character creation; tactical combat; physical dice with a seed-reproducible digital
fallback; a separate "sage" persona for out-of-character rules teaching; and a
host feedback channel (retcons + preferences) for steering the game.

Built for **pi** and **OpenCode** — open the repo, and the agent picks up the
rules of the game from `AGENTS.md` and the skills in `.agents/skills/`.

## Quickstart (fresh clone, 3 steps)

1. **Open the repo in pi or OpenCode.** Both load `AGENTS.md` (and
   `CLAUDE.md`, a symlink to it) automatically; both discover the nine
   skills under `.agents/skills/`.
2. **Say "start a campaign"** (or "create a character", "ask the sage", …).
   The agent interviews you and runs the scripts — you never touch them.
3. **Play.** Physical dice are the default, honor system: roll your own d20s
   and call out the faces; the agent logs every roll. No dice at hand — at the
   table or playing remotely? Just say so and the **DM rolls on your behalf**
   with the digital roller. Every digital roll is logged and
   seed-reproducible (deterministic with `--seed`), so nothing is fudged.

Want a feel for it first? `ledger/campaigns/the-forgotten-shore/` is a worked
example campaign — a wrecked merchant cog, false wrecking-lights, and a
question nobody has answered — with two validated characters and two journal
entries. Say "list campaigns" to see it.

## What's in the box

| path | what |
|---|---|
| `AGENTS.md` | always-on agent instructions (script catalog, personas, conventions) |
| `.agents/skills/` | `create-campaign`, `create-character`, `start-session`, `end-session`, `feedback`, `ask-sage`, `setup`, `dm-voice`, `dm-image` |
| `docs/personas/` | DM persona (honest world, three-layer voice) + sage persona (cites the SRD, read-only ledger) |
| `ledger/` | the game ledger — layout in `docs/ledger-schema.md`; sample campaign inside |
| `rules/` | vendored SRD 5.1 + 5.2.1 spell backfill, attribution in `rules/NOTICE.md` |
| `scripts/` | Python 3 stdlib tools, no install step — `dice`, `list-campaigns`, `list-characters`, `switch-campaign`, `rules-lookup`, `validate-character`, `export-character-sheet`, `speak-narration`, `draw-scene` |

## Optional features & API keys

The core game runs with **zero setup** — every script in `scripts/` is Python 3
stdlib. The optional features bootstrap through the `/setup` skill: the agent
checks what's missing on your machine, reports, and asks before installing or
writing anything. Nothing installs silently, ever.

| feature | what it unlocks | requirements |
|---|---|---|
| PDF character sheets | one-page player-facing PDF per character | `weasyprint` (pip, into a project `.venv/` the agent creates on your yes; also needs the system Pango library) |
| DM voice (TTS) | spoken narration & NPC dialogue via `scripts/speak-narration.py` | `gemini-api` CLI on PATH + your Gemini API key in `.env.local` |
| Scene images | on-demand scene art via `scripts/draw-scene.py` | your Cloudflare account ID + API token in `.env.local` (Workers AI FLUX.1 [schnell]; free daily tier resets 00:00 UTC; failures degrade to a copyable prompt file) |

**Where your API key goes:** the agent writes it to `.env.local` at the repo
root (gitignored, never committed, never echoed). Prefer filling it in by
hand? `cp .env.example .env.local` and paste your key over the placeholder —
`.env.example` lists every optional key with comments. You only ever paste the key
into the chat when `/setup` asks for it by name; per-feature requirements and
check commands live in `docs/setup/requirements-registry.md`. TTS uses the
Gemini free tier (one `.wav` clip per narration block; the script prints the
file path — playback is yours). Scene images use the Cloudflare Workers AI
free daily tier (quota resets 00:00 UTC); the prompt for every scene is
persisted first, so even without any setup you get a copyable
`<scene>.prompt.txt` to paste into any image tool. Media files land in the
campaign's gitignored `dm-media/` dir and stay until you delete them.

## The honor-system dice

Physical dice are the default: players roll and report faces, the DM logs them
(`log "1d20+5" 14`), and the append-only `rolls.jsonl` in each campaign is the
audit trail. When there are no physical dice — the table ran out, or you're
playing remotely — the **DM rolls on your behalf**: just ask, and every player
roll goes through the same digital roller the DM uses for monsters. All
digital rolls (`roll "1d20+5"`) are seed-reproducible (with `--seed`) and
logged — never fudged, never secret.

## Attribution

All rules content is the CC-BY-4.0 **System Reference Document 5.1** by Wizards
of the Coast (with a small, separately-attributed SRD 5.2.1 spell backfill),
vendored as markdown. Full attribution, modification disclosure, and the list
of what is deliberately NOT included: `rules/NOTICE.md`. This project is not
affiliated with or endorsed by Wizards of the Coast; it is "5E compatible" in
the sense permitted by the SRD.

Planned with the wayfinder skill — the original map (and the whole decision
trail) lives in the closed issues on the tracker.
