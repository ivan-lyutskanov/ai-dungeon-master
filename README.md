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
   `CLAUDE.md`, a symlink to it) automatically; both discover the six skills
   under `.agents/skills/`.
2. **Say "start a campaign"** (or "create a character", "ask the sage", …).
   The agent interviews you and runs the scripts — you never touch them.
3. **Play.** Physical dice, honor system: roll your own d20s and call out the
   faces; the agent logs every roll. A seed-reproducible digital fallback exists (deterministic with --seed)
   for any roll on request.

Want a feel for it first? `ledger/campaigns/the-forgotten-shore/` is a worked
example campaign — a wrecked merchant cog, false wrecking-lights, and a
question nobody has answered — with two validated characters and two journal
entries. Say "list campaigns" to see it.

## What's in the box

| path | what |
|---|---|
| `AGENTS.md` | always-on agent instructions (script catalog, personas, conventions) |
| `.agents/skills/` | `create-campaign`, `create-character`, `start-session`, `end-session`, `feedback`, `ask-sage`, `setup` |
| `docs/personas/` | DM persona (honest world, three-layer voice) + sage persona (cites the SRD, read-only ledger) |
| `ledger/` | the game ledger — layout in `docs/ledger-schema.md`; sample campaign inside |
| `rules/` | vendored SRD 5.1 + 5.2.1 spell backfill, attribution in `rules/NOTICE.md` |
| `scripts/` | Python 3 stdlib tools, no install step — `dice`, `list-campaigns`, `list-characters`, `switch-campaign`, `rules-lookup`, `validate-character` |

Optional features (e.g. PDF character sheets) bootstrap through the `/setup`
skill — the agent reports what's missing and asks before installing anything.

## The honor-system dice

Physical dice are the default: players roll and report faces, the DM logs them
(`log "1d20+5" 14`), and the append-only `rolls.jsonl` in each campaign is the
audit trail. Digital rolls (`roll "1d20+5"`) are seed-reproducible (with --seed) and on request —
never fudged, never secret.

## Attribution

All rules content is the CC-BY-4.0 **System Reference Document 5.1** by Wizards
of the Coast (with a small, separately-attributed SRD 5.2.1 spell backfill),
vendored as markdown. Full attribution, modification disclosure, and the list
of what is deliberately NOT included: `rules/NOTICE.md`. This project is not
affiliated with or endorsed by Wizards of the Coast; it is "5E compatible" in
the sense permitted by the SRD.

Planned with the wayfinder skill — see the issue tracker for the map.
