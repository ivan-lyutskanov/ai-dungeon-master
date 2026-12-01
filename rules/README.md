# rules/ — vendored rules content

This directory holds the project's rules source of truth: the **CC-BY-4.0 licensed
SRD 5.1** (2014 rules), a small **SRD 5.2.1 spell backfill**, and stubs for our own
original content. Everything WotC-authored lives here and nowhere else — agent
personas, skills, and ledgers must cite or link into this tree, never inline its
text outside `rules/`.

```
rules/
├── README.md                  # you are here
├── NOTICE.md                  # REQUIRED attribution: WotC sentences verbatim + modification disclosure
├── LICENSE-CC-BY-4.0          # full license text (self-contained offline copy)
├── PROVENANCE.json            # upstream repo, commit SHA, fetch date, spell provenance
├── manifest.json              # GENERATED: section map of the vendored trees
├── index/                     # GENERATED: name index + PHB->SRD spell alias map
│   ├── names.json             #   name -> list of file paths (relative to rules/)
│   └── aliases.json           #   PHB spell name -> de-branded SRD name ("Bigby's Hand" -> "Arcane Hand")
├── srd-5.1/                   # SRD 5.1 markdown, copied verbatim from upstream
│   ├── _upstream/SRD_CC_v5.1.untouched.md   # pristine upstream single file (for diffing)
│   ├── Races/ Classes/ Backgrounds/ Feats/ Spells/ Monsters/ Magic Items/
│   ├── Equipment/ Combat/ Conditions/ Environment/ Gods/ Diseases/ Madness/
│   └── Planes/ Abilities/ Movement/ Resting/ Spellcasting/ Time/ Traps/
│       Between Adventures/ Character/ NPCs/ Objects/ Poisons/
├── srd-5.2.1-backfill/        # 10 spells under the SEPARATE 5.2.1 attribution (2024 mechanics!)
│   └── _upstream/SRD_CC_v5.2.1.untouched.md # pristine 5.2.1 single file (for diffing)
└── homebrew/                  # OUR original content (stub) — never WotC's
```

## How to refresh (re-vendor)

1. Re-clone or update the upstream repo: `git clone https://github.com/your5e/5e-srd-markdown`.
2. Record the pinned commit: `git -C 5e-srd-markdown rev-parse HEAD`.
3. Replace the tree: `cp -r 5e-srd-markdown/dnd/51/markdown/. rules/srd-5.1/` and refresh
   `rules/srd-5.1/_upstream/SRD_CC_v5.1.untouched.md` the same way (for the 5.2.1 backfill:
   refresh `rules/srd-5.2.1-backfill/_upstream/SRD_CC_v5.2.1.untouched.md` too).
4. Update `commit`/`fetched_at` in `rules/PROVENANCE.json` and `rules/NOTICE.md`.
5. Regenerate the index: `python3 scripts/build-rules-index.py`.
6. Diff `rules/srd-5.1/**` against `_upstream/SRD_CC_v5.1.untouched.md` conceptually: the
   vendored tree should track upstream exactly. Do **not** hand-edit files under
   `rules/srd-5.1/` or `rules/srd-5.2.1-backfill/` — local corrections belong in
   `rules/homebrew/` or `rules/NOTICE.md`, so the "indicate modifications" duty stays honest.

## How to look things up

- Script (used by both personas): `python3 scripts/rules-lookup.py "<name>"` — resolves
  PHB spell names through the alias map, searches the 5.1 tree and the 5.2.1 backfill.
- Raw: open `rules/index/names.json`, or browse the trees directly.

## What is NOT here (do not "helpfully" add it)

- **All subclasses except one per class** (Champion, Berserker, Life Domain, …).
- **All backgrounds except Acolyte; all feats except Grappler.**
- **9 races only**, one subrace each (Dwarf/Hill, Elf/High, Halfling/Lightfoot,
  Gnome/Rock, Human, Dragonborn, Half-Elf, Half-Orc, Tiefling).
- **32 of the 42 PHB spells missing from SRD 5.1** — see `NOTICE.md`; the other 10 are
  backfilled from SRD 5.2.1 in `srd-5.2.1-backfill/`. The 32 are unobtainable under any
  open license (the 2024 SRD cut or renamed them); future original replacements go in
  `homebrew/`.
- **Product Identity monsters**: beholder, mind flayer/illithid, umber hull family
  (umber hulk), yuan-ti, githyanki/githzerai, displacer beast, slaadi, tanar'ri/baatezu,
  gauth, carrion crawler — no stat blocks, mentions in prose are not a license grant.
- Named setting content (Forgotten Realms deities tables aside), the Artificer class,
  and everything from Xanathar's/Tasha's/DM's Guild.

These gaps must be **surfaced in-product** (see `AGENTS.md` → content-gap warnings), not
silently papered over.

## Licensing ground rules

- One license per directory; each non-original subtree carries its own attribution
  (`NOTICE.md` covers the WotC material).
- WotC's attribution sentences are reproduced **verbatim** — never paraphrase, never add
  other Wizards attributions. Compatibility claims may only be "5E compatible".
- No trademark rights: "Dungeons & Dragons", "D&D", "Player's Handbook", "Monster Manual"
  etc. are WotC trademarks and stay off our branding.
