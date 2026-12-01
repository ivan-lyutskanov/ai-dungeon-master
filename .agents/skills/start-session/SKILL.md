---
name: start-session
description: Open a play session of the active campaign — load context and open with a "previously on" recap. Use at the top of every play session.
---

# start-session (stub)

Ritual per decision #8. Order matters — context before fiction.

1. Confirm the active campaign (`scripts/list-campaigns.py`, `*` marker); if the
   host names a different one, switch explicitly with
   `scripts/switch-campaign.py <slug>` and say so.
2. Read, in this order: `state/session.md`, `state/combat.md` (mid-fight resume
   must be exact), `state/quests.md`, `state/npcs.md`, the latest journal entries,
   `preferences/campaign.md` and `ledger/preferences/global.md`.
3. Read the current adventure (`campaigns/<slug>/adventures/…`) — the next beat,
   not the whole thing.
4. Verify sheets: `scripts/validate-character.py` (all characters); surface
   WARNs, fix nothing silently.
5. **Open in-voice**: a "previously on" recap in the DM's cinematic layer
   (2nd person, present tense), ending on the open hook. Mechanics and
   bookkeeping stay in the flat meta-voice.
6. Log any physical dice through `scripts/dice.py log` from here on.
