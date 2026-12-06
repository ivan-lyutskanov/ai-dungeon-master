---
active_campaign: the-forgotten-shore
updated: 2026-11-29
---

# Ledger

The active campaign pointer. `switch-campaign` rewrites `active_campaign`.
Campaigns live in `campaigns/<slug>/`; nothing else is stored here — the
campaign list is discovered by scanning directories (no index to drift).
