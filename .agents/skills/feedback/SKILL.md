---
name: feedback
description: Host-only feedback channel — retcon/replay a played scene or register a standing preference. Use only when the host asks to change the game or the table.
---

# feedback (stub)

Host-only writes; players may suggest but the host decides (decision #11).

## Retcon

1. Identify the played outcome to rewrite (host names it; replay = re-narrate
   from a host-named checkpoint, state reflects the replayed version).
2. Rewrite `state/` and `characters/` as needed. **`state/rolls.jsonl` is never
   edited.** Old journal entries are never edited.
3. Disclose before→after in the NEXT journal entry ("retcon: before X, now Y").

## Preference

1. Write it immediately to `preferences/campaign.md` (campaign scope) or
   `ledger/preferences/global.md` (global) with a citable ID
   (`pref-c-NNN` / `pref-g-NNN`).
2. Campaign wins over global on conflict; flag genuine contradictions to the
   host instead of silently choosing.
3. Mention the registration in the journal mid-session. Preferences are visible
   in the repo but never announced at the table unless the host chooses;
   private-marking available on request.
