---
name: create-campaign
description: Run the campaign-creation interview and produce an approved Campaign Brief. Use when the host wants to start a NEW campaign (not to resume an existing one — use start-session).
---

# create-campaign (stub)

Run the interview, then write `ledger/campaigns/<slug>/campaign.md` per
`docs/ledger-schema.md`. Full question-by-question detail: follow the spine below
exactly; prose guidance lives in `docs/personas/dm.md` (voice) and
`docs/ledger-schema.md` (schema).

## Interview spine (decision #6 — adaptive, but this checklist is fixed)

1. **Seed** — offer 2–3 preset seeds plus free-form homebrew.
2. **Setting** — anchor to the seed (free-form allowed).
3. **Tone** — prose, not a slider; capture it in the host's words.
4. **Arc** — intent, not contract; the DM may adapt it as play reveals.
5. **Party size + start level** — SRD 5.1 starting options.
6. **Advancement** — default milestone; confirm XP alternative.
7. **Names** — DM proposes 1–3 campaign names; host picks or rewrites.

NO safety-boundaries question — the host raises constraints organically; record
them verbatim in frontmatter `content_boundaries` when they appear.

## Output

- Approved Campaign Brief: frontmatter machine facts + prose soul (pitch/vibe).
- Then the DM drafts a **vetoable opening adventure** (lives in
  `campaigns/<slug>/adventures/`, referenced from `state/session.md`).
- Creation does NOT activate the campaign — activation is a separate, explicit
  `scripts/switch-campaign.py <slug>` step with the host's go-ahead.
- Validate nothing at this stage beyond schema conformance; characters come next
  via `create-character`.
