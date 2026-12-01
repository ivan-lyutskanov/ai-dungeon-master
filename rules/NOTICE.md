# Attribution and Licensing Notices

Every subtree of `rules/` that is not this project's own writing carries its own
attribution. Never mix licenses in one directory; never imply Wizards of the Coast
endorsement; never put WotC text outside `rules/`.

## System Reference Document 5.1 (Wizards of the Coast)

This work includes material taken from the System Reference Document 5.1 ("SRD 5.1") by Wizards of the Coast LLC and available at https://dnd.wizards.com/resources/systems-reference-document. The SRD 5.1 is licensed under the Creative Commons Attribution 4.0 International License available at https://creativecommons.org/licenses/by/4.0/legalcode.

(That sentence is WotC's required attribution statement, reproduced verbatim per the
SRD 5.1 Legal Information page; it also instructs that no other attribution regarding
Wizards be included. The statement's URL is WotC's legacy page; the SRD is now served
from https://www.dndbeyond.com/srd.)

Section 5 of CC-BY-4.0 includes a Disclaimer of Warranties and Limitation of Liability that
limits Wizards of the Coast's liability to you. The full license text is vendored at
`rules/LICENSE-CC-BY-4.0`.

This project is not affiliated with, endorsed by, sponsored by, or approved by Wizards of the
Coast LLC. It is "5E compatible" only in the sense permitted by the SRD 5.1 Legal Information
page. "Dungeons & Dragons", "D&D", "Player's Handbook", "Dungeon Master", "Monster Manual",
"d20 System" and "Wizards of the Coast" are trademarks of Wizards of the Coast LLC and are not
licensed under CC-BY-4.0; they are used here for identification purposes only.

### Indication of modifications (CC-BY-4.0 §3(a)(1)(B))

The material under `rules/srd-5.1/` is a **modified** form of the SRD 5.1:

1. Converted from the official PDF to Markdown (upstream conversion by
   `your5e/5e-srd-markdown`, commit f1f5060fd975aa2ffc3e4b336560ded479934d80, fetched 2026-12-01;
   see `rules/PROVENANCE.json`). Upstream's documented conversion changes include:
   multi-row table headers compressed to a single row (Markdown limitation); a "Traits" header
   added in monster stat blocks; a "Components" typo fixed in *contagion*; "Petrifying Gaze" set
   to bold italics for consistency; several mid-header tables split into multiple tables (armor
   types, saddles, scrying, tack/harness/drawn vehicles, weapon types); Fantasy-Historical
   Pantheon ordering rearranged so each pantheon's deity table appears inside its description;
   subclass introduction headers added for Barbarian, Bard, Cleric and Druid; monster ability
   tables reformatted to score/modifier/saving-throw layout.
2. Our own changes: the upstream `dnd/51/markdown/**` tree was copied verbatim into
   `rules/srd-5.1/` (no file content edits, no reorganization), a pristine copy of the upstream
   conversion is retained at `rules/srd-5.1/_upstream/SRD_CC_v5.1.untouched.md` for diffing, and
   a generated `rules/manifest.json` + `rules/index/` name/alias index were added next to the
   tree. **No rules text was altered by us.** Any future edits to rules text will be recorded
   here.

## System Reference Document 5.2.1 backfill (Wizards of the Coast)

This work includes material from the System Reference Document 5.2.1 ("SRD 5.2.1") by Wizards of the Coast LLC, available at https://www.dndbeyond.com/srd. The SRD 5.2.1 is licensed under the Creative Commons Attribution 4.0 International License, available at https://creativecommons.org/licenses/by/4.0/legalcode.

That is the SRD 5.2.1 Legal Information attribution statement (reproduced from
`dnd/521/SRD_CC_v5.2.1.untouched.md` upstream (vendored at
`rules/srd-5.2.1-backfill/_upstream/` for offline verification); one conversion-artifact space inside the
license URL was removed). It is a **different** sentence from the 5.1 one and applies only to
`rules/srd-5.2.1-backfill/`. Those ten spell files carry **2024 (5.2.1) mechanics** — they are
mixed into a 2014-rules (5.1) game deliberately, per the settled content-gap decision
(wayfinder ticket #14). Provenance: `your5e/5e-srd-markdown` commit
f1f5060fd975aa2ffc3e4b336560ded479934d80, fetched 2026-12-01; see `rules/PROVENANCE.json`.

## Content that is NOT included (and must not be added)

SRD 5.1 deliberately omits: all subclasses except one per class; all backgrounds except
Acolyte; all feats except Grappler; all races/subraces except the nine listed in the SRD; 42
PHB spells; and all "Product Identity" creatures (beholder, gauth, carrion crawler, tanar'ri,
baatezu, displacer beast, githyanki, githzerai, mind flayer, illithid, umber hulk, yuan-ti).
These must never be copied from non-open sources (PHB/DMG/MM text, D&D Beyond, Fan Content
Policy material) into this repo.

Of the 42 PHB spells missing from SRD 5.1, only **10 are present in SRD 5.2.1** (the 2024
rules cut or renamed the other 32), so only those 10 are backfilled. The remaining **32 spells
— arcane gate, armor of Agathys, arms of Hadar, aura of purity, aura of vitality, banishing
smite, beast sense, blade ward, blinding smite, circle of power, cloud of daggers, compelled
duel, conjure barrage, conjure volley, cordon of arrows, crown of madness, crusader's mantle,
destructive wave, elemental weapon, feign death, friends, grasping vine, hail of thorns,
hunger of Hadar, lightning arrow, staggering smite, swift quiver, telepathy, thorn whip,
thunderous smite, witch bolt, wrathful smite — are unavailable under any open license** and
are honest content gaps. They are candidates for future ORIGINAL content in
`rules/homebrew/` (WotC explicitly encourages creators to write their own options); do not
author them as part of the scaffold.

Content in `rules/homebrew/` is original work by this project's authors and is NOT Wizards of
the Coast content.

## Other sources (if/when vendored)

- `rules/third-party/a5e-srd/` — A5E System Reference Document (A5ESRD) by EN Publishing,
  licensed under CC-BY-4.0 / OGL 1.0a / ORC. See that directory's `NOTICE.md`. Not vendored yet.
- `rules/third-party/cc-by-sa-homebrew/` — community homebrew under CC-BY-SA 3.0; adaptations
  must remain CC-BY-SA. See that directory's `NOTICE.md`. Not vendored yet.
