---
name: end-session
description: Close a play session of the active campaign — journal recap, XP/loot, state rewrite, git commit. Use when the host confirms the session is ending.
---

# end-session (stub)

Ritual per decision #8. The host confirms the ending point ("scene pacing with
host-confirmed endings") before you start.

1. **Journal recap** — APPEND `journal/session-NNN.md`: what happened, table
   rulings made (flagged as rulings), retcon disclosures (before→after),
   preference registrations. Never edit old journal entries.
2. **XP/loot** — milestone progression check against the Campaign Brief, or XP
   if the campaign uses it; apply via sheet updates (script-mutated).
3. **State rewrite** — update `state/session.md` (where the story stands),
   `combat.md` (empty or mid-fight exact state), `quests.md`, `npcs.md`.
4. **Git commit** — the ledger's audit trail; one commit per session end.
5. Close in-voice with a forward hook; log any pending physical-dice reports
   through `scripts/dice.py log` first — dice history is never edited later.
