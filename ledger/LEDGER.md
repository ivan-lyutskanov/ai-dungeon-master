---
active_campaign: the-eleven-silent-days
updated: 2026-11-29
---

# Ledger

The active campaign pointer. `switch-campaign` rewrites `active_campaign`.
Campaigns live in `campaigns/<slug>/`; nothing else is stored here — the
campaign list is discovered by scanning directories (no index to drift).
