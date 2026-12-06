# Research: Sourcing, licensing, and gap analysis for vendoring SRD 5.1

> Design-provenance document: the licensing/legal backbone for everything
> under `rules/` — `rules/NOTICE.md` implements the attribution plan drafted
> here; the content-gap list and safe-fill strategy remain the reference for
> any future homebrew or re-vendoring work.
> Wayfinder research ticket #2 — repo `ivan-lyutskanov/ai-dungeon-master`
> Intended path in repo: `docs/research/srd-5.1-sourcing.md`
> Intended branch: `research/srd-5.1-sourcing`
> Prepared by: research subagent (web research only; no shell access — parent runs git/gh steps)
> Research date: 2026-11-27

## Summary

The canonical SRD 5.1 is published by Wizards of the Coast as a PDF under **CC-BY-4.0** (dual-licensed with OGL 1.0a for the same content), officially downloadable from D&D Beyond's SRD page. There is **no official WotC markdown release**, so for clean markdown the best primary-adjacent option is to convert the official PDF yourself, or vendor a well-maintained community conversion — the strongest candidates are `your5e/5e-srd-markdown` (both SRD 5.1 and 5.2.1, cleaned, per-section files, documents every conversion change) and `oldmanumby/dnd.srd.5.1` (492 stars, Obsidian-friendly, re-mastered line by line). CC-BY-4.0 attribution requires retaining WotC's exact attribution statement, a notice pointing at the license (text or URI), the copyright notice if supplied, a disclaimer-of-warranties notice, a URI to the source, **and an explicit indication that you modified the material** — plus you may not imply WotC endorsement and get no trademark rights (so "5E compatible" is allowed, "official D&D" is not). The big content gap: SRD 5.1 ships only **one subclass per class, one background (Acolyte), one feat (Grappler), 9 races with one subrace each, ~319 of the PHB's 361 spells**, and no Product Identity monsters (beholder, mind flayer/illithid, umber hulk, yuan-ti, githyanki, displacer beast, slaadi, etc.). Licensing-safe alternatives: write your own options (WotC explicitly encourages this), use SRD 5.2.1 (CC-BY-4.0, more feats/backgrounds/species), or vendor third-party content that carries its own open license (A5E SRD by EN Publishing — CC-BY-4.0/OGL 1.0a/ORC; CC-BY-SA homebrew wikis), never PHB text.

---

## Findings

### 1. Where the authoritative SRD 5.1 comes from (primary sources)

1. **Official page** — Wizards' SRD hub lives at https://www.dndbeyond.com/srd (the legacy `dnd.wizards.com/resources/systems-reference-document` URL redirects/aliases to it). The page was **last updated March 02, 2026** and offers English + localized downloads for SRD v5.1 under *both* Creative Commons and OGL 1.0a, plus SRD v5.2/v5.2.1 and a "Converting to SRD v5.2.1" guide. [D&D Beyond — SRD](https://www.dndbeyond.com/srd)
2. **Official SRD 5.1 PDF (CC-BY-4.0 edition)** — current canonical URL: `https://media.dndbeyond.com/compendium-images/srd/5.1/SRD_CC_v5.1.pdf`; the original 2023 WotC-media URL `https://media.wizards.com/2023/downloads/dnd/SRD_CC_v5.1.pdf` is still cited inside the document and by third parties. Localized variants exist (`..._DE`, `_ES`, `_FR`, `_IT`). [SRD_CC_v5.1.pdf](https://media.dndbeyond.com/compendium-images/srd/5.1/SRD_CC_v5.1.pdf) · [D&D Beyond — SRD downloads](https://www.dndbeyond.com/srd)
3. **Official SRD 5.1 PDF (OGL 1.0a edition)** — `https://media.dndbeyond.com/compendium-images/srd/5.1/SRD-OGL_V5.1.pdf` (legacy mirror: `https://media.wizards.com/2016/downloads/DND/SRD-OGL_V5.1.pdf`). Same rules content; the Legal Information page differs and the OGL edition carries the Product Identity declaration and OGL §15 copyright notices. [SRD-OGL_V5.1.pdf](https://media.dndbeyond.com/compendium-images/srd/5.1/SRD-OGL_V5.1.pdf)
4. **Mirror of record for provenance** — Wikimedia Commons hosts the same released PDF (`File:Dungeons & Dragons System Reference Document v5.1 (2023).pdf`, 403 pages, released 27 January 2023), useful as a checksum/provenance witness if the WotC/D&D Beyond URLs move. [Wikimedia Commons](https://commons.wikimedia.org/wiki/File:Dungeons_%26_Dragons_System_Reference_Document_v5.1_(2023).pdf)
5. **Dual licensing is explicit** — WotC FAQ: "The full contents of SRD 5.1 are now released under both the terms of OGL 1.0a and the Creative Commons Attribution 4.0 International ('CC-BY-4.0')… You may choose which license to publish your SRD 5.1 content under… Content you publish under Creative Commons must use its attribution terms as specified in its SRD 5.1 preamble." It also states SRD 5.1's CC release is **irrevocable** and that all *future* SRD versions will be CC-only. [D&D Beyond — SRD FAQ](https://www.dndbeyond.com/srd)
6. **There is no official markdown/JSON/XML release.** WotC ships PDF only. Any markdown you vendor is either your own conversion or a community conversion — which is exactly why the attribution "indicate if modified" clause matters.

### 2. Clean-markdown candidates for vendoring (community repos)

| Repo | What it is | License metadata | Activity / signal | Notes for us |
|---|---|---|---|---|
| **`your5e/5e-srd-markdown`** | SRD 5.1 **and** 5.2.1 converted with `marker`, then hand/script-cleaned; ships pristine `SRD_CC_v5.1.untouched.md`, cleaned single file `SRD_CC_v5.1.md`, per-section tree `dnd/51/markdown/**` (Races, Classes, Spells by level, Monsters, Magic Items by rarity, Conditions, Equipment…), an Obsidian vault zip, and CI + test suites for the cleaning scripts | GitHub reports **no LICENSE file** (`"license": null`) — the content inherits CC-BY-4.0 from the SRD; README carries the required attribution block | created 2025-07-25, last push 2025-10-29, 5 stars, 4 forks, 0 open issues | **Best technical fit**: cleanest markdown, per-section files, and it *publishes its full list of conversion changes* (multi-row table compression, added "Traits" header in statblocks, Contagion typo fix, table splits for armor/saddles/scrying/tack/weapons, pantheon reordering, subclass intro headers, monster ability-table reformat). Those notes are literally the "modifications" disclosure CC-BY-4.0 §3(a)(1)(B) wants. |
| **`oldmanumby/dnd.srd.5.1`** | "reForged" SRD 5.1: re-mastered, re-organized markdown (numbered chapters `01_Races/`, `02_Classes/`, `07_Spells/Spells_Each/…`), Obsidian/PKM-friendly, DOCX/ICML exports | GitHub reports **no LICENSE file** (`"license": null`); repo is flagged `is_template: true` | 492 stars, 127 forks, 3 open issues, last commit **2026-05-25** ("Updated Branding") | Most popular markdown SRD; heavily reorganized (not 1:1 with the PDF), so if we vendor it we are inheriting *someone else's* adaptation on top of WotC's — more modification-tracking burden. |
| **`vitusventure/5thSRD`** | Older 5thsrd.org markdown site (2016-era, based on SRD v5.1 OGL) | GitHub: "Other" | 214 stars, last significant activity old | Predates the CC release; attribution/OGL framing is stale. **Not recommended.** |
| **`palikhov/DND5E.SRD.Wiki`** | Fork of the oldmanumby line | none detected | 11 stars | Fork — skip in favour of upstream. |
| **`Open-RPG/System-Reference-Document-5.1`** | Single-file SRD 5.1 for tooling | "Other" | 1 star, 3 forks, last touched 2023 | Low signal. |
| **`crit-tech/sample-content`** | Small repo bundling the SRD 5.1 PDF *and* a markdown version with attribution | none detected | 2 stars | Useful only as a second example of correct attribution practice. |

Sources: [your5e/5e-srd-markdown](https://github.com/your5e/5e-srd-markdown) · [your5e README](https://github.com/your5e/5e-srd-markdown/blob/main/README.md) · [oldmanumby/dnd.srd.5.1](https://github.com/oldmanumby/dnd.srd.5.1/) · [vitusventure/5thSRD](https://github.com/vitusventure/5thSRD/) · [Open-RPG/System-Reference-Document-5.1](https://github.com/Open-RPG/System-Reference-Document-5.1) · [crit-tech/sample-content](https://github.com/crit-tech/sample-content)

**Recommendation:** vendor **`your5e/5e-srd-markdown`** content (per-section markdown tree for 5.1, optionally 5.2.1 later), pin an upstream commit SHA, and record its published conversion notes verbatim in our NOTICE file. If we want maximum legal cleanliness, re-derive from the official PDF ourselves and treat `your5e` as a cross-check — but that is real work (their pipeline is `marker` + `clean_srd.py` + a breakdown map + tests) and the license outcome is identical (CC-BY-4.0 either way), so it is not worth it.

### 3. Structured-data / API alternatives (if we ever want JSON instead of prose)

1. **`5e-bits/5e-database`** — the JSON corpus behind `dnd5eapi.co`; **MIT-licensed**, 943 stars, but GitHub reports **`"archived": true`** (read-only; last push 2026-10-02). Code/data license is MIT, but the *content* inside is still SRD-derived and needs the WotC attribution. [5e-bits/5e-database](https://github.com/5e-bits/5e-database)
2. **`5e-bits/5e-srd-api`** — MIT, 658 stars, **not archived**, serves the JSON at `https://www.dnd5eapi.co/api/...`. Known behaviour: `/api/classes/{index}/subclasses` returns exactly one result per class — i.e. the API faithfully mirrors the SRD's one-subclass limit (issue #396, closed as expected behaviour). [5e-bits/5e-srd-api](https://github.com/5e-bits/5e-srd-api) · [issue #396](https://github.com/5e-bits/5e-srd-api/issues/396)
3. **Open5e API** — `https://api.open5e.com/` (v2 now; v1 requires a `/v1/` prefix and is in maintenance). Django REST, documented at https://open5e.com/api-docs/. Repo license is "Other"/NOASSERTION, 220 stars, 33 open issues. Open5e itself states: "Some content you may be expecting was not released as part of the 5e SRD, so we aren't allowed to include it in this site." [open5e/open5e-api](https://github.com/open5e/open5e-api) · [Open5e](https://open5e.com/) · [API docs](https://open5e.com/api-docs/)
4. **Caveat for runtime APIs in a vendored repo:** hitting a third-party API at play time adds an availability/ToS dependency and does not remove the attribution duty. For this project, **vendored markdown is the right call**; keep the APIs as an optional enrichment path only.

### 4. Exactly what CC-BY-4.0 requires (license text, §3(a))

From the license legal code, §3(a)(1) — if you Share the Licensed Material (including in modified form) you must:

- **(A) retain, if supplied by the Licensor:**
  - (i) identification of the creator(s) and any others designated to receive attribution, in any reasonable manner requested by the Licensor;
  - (ii) **a copyright notice**;
  - (iii) **a notice that refers to this Public License**;
  - (iv) **a notice that refers to the disclaimer of warranties**;
  - (v) **a URI or hyperlink to the Licensed Material** to the extent reasonably practicable;
- **(B) indicate if You modified the Licensed Material and retain an indication of any previous modifications**; and
- **(C) indicate the Licensed Material is licensed under this Public License, and include the text of, or the URI or hyperlink to, this Public License.**

Plus:
- §3(a)(2): you may satisfy (A)–(C) "in any reasonable manner based on the medium, means, and context" — e.g. **a link to a separate attribution page is acceptable**. §3(a)(4): an Adapter's License you apply must not stop recipients from complying with CC-BY-4.0.
- §2(a)(4): **technical modifications** needed to exercise the rights (e.g. format conversion PDF→markdown) are permitted and "never produce Adapted Material" — but WotC's own conversion notes and our editorial changes are still modifications worth disclosing under §3(a)(1)(B).
- §2(a)(6) **No endorsement**: nothing lets you assert or imply you are "connected with, or sponsored, endorsed, or granted official status by" Wizards.
- §2(b)(2): **patent and trademark rights are NOT licensed** — "Dungeons & Dragons", "D&D", "Player's Handbook", "Monster Manual", "Dungeon Master", "d20 System", "Wizards of the Coast" remain off-limits as branding.
- §5: the material is provided **as-is**, with a disclaimer of warranties and limitation of liability (WotC's SRD preamble explicitly points at §5).
- License text placement: §3(a)(1)(C) allows *either* the full license text *or* a URI/hyperlink. Best practice for a vendored tree: ship the full `CC-BY-4.0` legal text in `rules/LICENSE-CC-BY-4.0` **and** link it from the NOTICE, so the vendored copy is self-contained offline.

Sources: [CC-BY-4.0 legal code](https://creativecommons.org/licenses/by/4.0/legalcode) · [CC BY 4.0 deed](https://creativecommons.org/licenses/by/4.0/deed.en) · [CC recommended attribution practices](https://wiki.creativecommons.org/Recommended_practices_for_attribution) · [What's New in 4.0 (link-to-attribution-page is explicitly OK)](https://creativecommons.org/version4/)

### 5. The exact wording WotC demands (SRD 5.1 "Legal Information" page, verbatim)

> The System Reference Document 5.1 is provided to you free of charge under the terms of the Creative Commons Attribution 4.0 International License ("CC-BY-4.0"). You are free to use this content in any manner permitted by that license as long as you include the following attribution statement in your own work:
>
> **This work includes material taken from the System Reference Document 5.1 ("SRD 5.1") by Wizards of the Coast LLC and available at https://dnd.wizards.com/resources/systems-reference-document. The SRD 5.1 is licensed under the Creative Commons Attribution 4.0 International License available at https://creativecommons.org/licenses/by/4.0/legalcode.**
>
> Please do not include any other attribution regarding Wizards other than that provided above. You may, however, include a statement on your work that it is "compatible with fifth edition" or "5E compatible."
>
> Section 5 of CC-BY-4.0 includes a Disclaimer of Warranties and Limitation of Liability that limits our liability to you.

Two practical consequences:
- **Use that sentence verbatim, character for character.** Do not paraphrase, do not add extra Wizards attributions. (Note the SRD 5.2.1 preamble uses a slightly different sentence — "material *from* the System Reference Document 5.2.1…" with `https://www.dndbeyond.com/srd` — so if we ever vendor 5.2.1 we must swap in *that* sentence, not reuse the 5.1 one.)
- The URL inside the required statement is the legacy `dnd.wizards.com/resources/systems-reference-document`. **Keep it as printed** (WotC says use their statement), and optionally add a parenthetical "now served from https://www.dndbeyond.com/srd" *outside* the quoted statement.
- Because the statement says "This work includes material taken from…", the natural home is a repo-root or `rules/`-level NOTICE that describes the whole vendored tree.

Sources: [SRD_CC_v5.1.pdf — Legal Information](https://media.wizards.com/2023/downloads/dnd/SRD_CC_v5.1.pdf) · [your5e README attribution block (same wording)](https://github.com/your5e/5e-srd-markdown/blob/main/README.md) · [SRD_CC_v5.2.1.pdf — Legal Information](https://media.dndbeyond.com/compendium-images/srd/5.2/SRD_CC_v5.2.1.pdf)

### 6. What is NOT in SRD 5.1 (verified against the SRD's own section tree)

Verified from the vendored candidate's file tree (`dnd/51/markdown/**` in `your5e/5e-srd-markdown`) plus WotC's own FAQ and secondary analyses:

1. **Subclasses — exactly one per class (12 total).** `Classes/Barbarian/Barbarian.md` … `Classes/Wizard/Wizard.md`, with a single archetype each: Path of the Berserker, College of Lore, Life Domain, Circle of the Land, Champion, Way of the Open Hand, Oath of Devotion, Hunter, Thief, Draconic Bloodline, The Fiend, School of Evocation. Everything else players expect — Arcane Trickster, Eldritch Knight, Battle Master, Assassin, Wild Magic, Abjuration, Circle of the Moon, Oath of the Ancients/Vengeance, College of Valor, Way of Shadow, Great Old One, Beast Master, Totem Warrior — **is absent**. [PostRoll SRD subclasses](https://postroll.app/reference/5e/classes/subclasses) · [5e-bits issue #396 (API returns 1 subclass/class, by design)](https://github.com/5e-bits/5e-srd-api/issues/396) · [foundryvtt/dnd5e #7252 (users confused by one subclass)](https://github.com/foundryvtt/dnd5e/issues/7252)
2. **Backgrounds — one only: Acolyte.** The tree contains `Backgrounds/Acolyte.md` and nothing else (PHB has 13). WotC FAQ: "The goal of the SRD is to allow users to create new content, not to replicate the text of the whole game. We encourage players, DMs, and publishers to come up with their own backgrounds and feats." [D&D Beyond — SRD FAQ](https://www.dndbeyond.com/srd)
3. **Feats — one only: Grappler.** The tree contains `Feats/Feats.md` + `Feats/Grappler.md`; PHB has 42. Confirmed independently ("there being only 1 of 42 feats is a significant difference"; RollQuest lists "D&D 2014 SRD 5.1 — 1 feat" vs "SRD 5.2.1 — 17 feats"). [RPG.SE 94387](https://rpg.stackexchange.com/questions/94387/what-do-the-core-three-books-provide-that-is-not-already-in-the-basic-rules-srd) · [RollQuest feat comparison](https://www.rollquest.io/dnd/feats)
4. **Races — 9, with one subrace each.** Dwarf (**Hill** only), Elf (**High** only), Halfling (**Lightfoot** only), Gnome (**Rock** only), Human, Dragonborn, Half-Elf, Half-Orc, Tiefling — confirmed by reading the SRD text directly (each race section carries exactly one subrace heading). Missing: Mountain Dwarf, Wood Elf, **Drow**, Stout Halfling, Forest Gnome, and every non-PHB race players reach for (Aasimar, Goliath, Firbolg, Kenku, Tabaxi, Genasi, Warforged, Changeling, Shifter…). [SRD 5.1 Races text](https://media.wizards.com/2023/downloads/dnd/SRD_CC_v5.1.pdf) · [DIY Dungeon SRD race list](https://www.diydungeonrpg.com/en/srd/races)
5. **Spells — 319 of the PHB's 361 (42 missing).** Documented diff: *arcane gate, armor of Agathys, arms of Hadar, aura of life, aura of purity, aura of vitality, banishing smite, beast sense, blade ward, blinding smite, chromatic orb, circle of power, cloud of daggers, compelled duel, conjure barrage, conjure volley, cordon of arrows, crown of madness, crusader's mantle, destructive wave, dissonant whispers, elemental weapon, ensnaring strike, feign death, friends, grasping vine, hail of thorns, **hex**, hunger of Hadar, lightning arrow, phantasmal force, power word heal, ray of sickness, searing smite, staggering smite, swift quiver, telepathy, thorn whip, thunderous smite, tsunami, witch bolt, wrathful smite.* Pattern: anything not in the 3E SRD and new in 5e got cut — which disproportionately hits Warlock, Paladin and Ranger spell lists. [za3k — SRD vs PHB spell diff](https://blog.za3k.com/dd-spells-srd-vs-5e-players-handbook/)
6. **Named spells are de-branded.** *Bigby's Hand* → **Arcane Hand**, *Mordenkainen's Sword* → **Arcane Sword**, *Nystul's Magic Aura* → **Arcanist's Magic Aura**, *Tasha's Hideous Laughter* → **Hideous Laughter**, *Evard's Black Tentacles* → **Black Tentacles**, *Drawmij's Instant Summons* → **Instant Summons**, *Leomund's Secret Chest/Tiny Hut* → **Secret Chest/Tiny Hut**, *Melf's Acid Arrow* → **Acid Arrow**, *Mordenkainen's Faithful Hound / Magnificent Mansion / Private Sanctum* → **Faithful Hound / Magnificent Mansion / Private Sanctum**, *Otiluke's Freezing/Resilient Sphere* → **Freezing/Resilient Sphere**, *Otto's Irresistible Dance* → **Irresistible Dance**, *Rary's Telepathic Bond* → **Telepathic Bond**, *Tenser's Floating Disk* → **Floating Disk**. Any code/UI that looks up PHB spell names must map these. [za3k](https://blog.za3k.com/dd-spells-srd-vs-5e-players-handbook/) · [D&D Beyond forum on SRD inclusion logic](https://www.dndbeyond.com/forums/d-d-beyond-general/general-discussion/236369-what-is-the-logic-of-srd-content-inclusion)
7. **Monsters — Product Identity creatures are excluded entirely.** The OGL 5.1 edition's PI list names: beholder, gauth, carrion crawler, tanar'ri, baatezu, displacer beast, githyanki, githzerai, mind flayer, illithid, umber hulk, yuan-ti. They are *mentioned* in SRD prose ("The quintessential aberrations are aboleths, beholders, mind flayers, and slaadi") but **no stat blocks** — a mention is not a grant. SRD 5.1's bestiary is ~317 creatures vs the Monster Manual's much larger set; SRD 5.2 goes further and strips the names too ("Names like Strahd, Orcus, and Tiamat won't appear in SRD 5.2"), also excluding Aasimar and Artificer. [RPG.SE 209946](https://rpg.stackexchange.com/questions/209946/can-iconic-monsters-like-beholders-and-illithids-be-used-via-the-srd-for-dd-5th) · [RPG.SE 94387](https://rpg.stackexchange.com/questions/94387/what-do-the-core-three-books-provide-that-is-not-already-in-the-basic-rules-srd) · [D&D Beyond — SRD FAQ](https://www.dndbeyond.com/srd) · [317-creature SRD index](https://silvariansnotes.com/tools/monsters/2014/all/)
8. **Also absent:** all setting content (Forgotten Realms, Greyhawk, Eberron, Ravenloft), named NPCs/artifacts, most DMG magic-item tables' named items beyond the SRD subset, the Artificer class entirely, most of Xanathar's/Tasha's optional rules, and all DM's Guild material. Forgotten Realms is explicitly a DM's Guild-only lane. [D&D Beyond — SRD overview table](https://www.dndbeyond.com/srd)

### 7. Licensing-safe ways to fill those gaps

1. **Write our own (best option, zero legal risk).** WotC's FAQ explicitly encourages creators to "come up with their own backgrounds and feats". For an AI-DM project, generating original subclasses/backgrounds/feats *in the SRD's mechanical idiom* is both safe and on-brand. Anything we author is ours; if we publish, we add our own OGL/CC statement as appropriate. [D&D Beyond — SRD FAQ](https://www.dndbeyond.com/srd)
2. **Use SRD 5.2.1 (CC-BY-4.0) to backfill.** Same license, more options: 12 classes with one subclass each, 9–10 species, **4 backgrounds, 17 feats** (incl. 4 fighting styles + epic boons), 339 spells, 330 creatures, plus a 2024-rules glossary and Gameplay Toolbox. Downside: it is the *2024* ruleset — mechanics differ from 2014 (species ability-score rules, weapon mastery, etc.), so mixing 5.1 and 5.2.1 in one character builder requires deliberate reconciliation. Available at `https://media.dndbeyond.com/compendium-images/srd/5.2/SRD_CC_v5.2.1.pdf` and in markdown from `your5e/5e-srd-markdown` (`dnd/521/`). [SRD v5.2.1 PDF](https://media.dndbeyond.com/compendium-images/srd/5.2/SRD_CC_v5.2.1.pdf) · [SRD 5.2.1 contents](https://dd2024.fr/about-the-srd) · [Converting to SRD 5.2.1](https://media.dndbeyond.com/compendium-images/srd/guide/converting-to-srd-5.2.1.pdf)
3. **A5E SRD (Level Up: Advanced 5th Edition) by EN Publishing** — a deliberately "fully-featured, non-rescindable" 5e-compatible SRD: the *entire* core rulebooks (Adventurer's Guide, Monstrous Menagerie, Trials & Treasures) are released under **CC-BY-4.0**, **OGL 1.0a**, and **ORC** simultaneously, with published attribution wording ("This work includes material taken from the A5E System Reference Document (A5ESRD) by EN Publishing…"). It contains many more subclasses, backgrounds, feats and monsters than WotC's SRD, including 5e-compatible versions of archetypes WotC withheld. Best single source of *legally usable breadth*. It is a distinct game (A5E) though — 5e-compatible, not 5e-identical, so treat it as a separate `rules/a5e/` namespace with its own attribution. [A5ESRD](https://a5esrd.com/a5esrd) · [A5ESRD + CC download](https://a5esrd.com/5esrd) · [EN Publishing announcement](https://www.levelup5e.com/news/en-publishing-launches-advanced-5e-srd) · [Core rulebooks complete under OGL/CC/ORC](https://www.levelup5e.com/news/a5esrd-core-rulebooks-now-all-completed) · [How to use the OGL](https://a5esrd.com/how-to-use-the-open-game-license)
4. **Third-party OGL 1.0a / ORC publishers** (Kobold Press, EN Publishing, MCDM, etc.) — usable only by following OGL 1.0a mechanics: reproduce the full OGL text, declare Open Game Content vs Product Identity, and update §15 with the upstream copyright notices. Heavier compliance burden than CC-BY-4.0; prefer CC/ORC sources when available. [A5E — OGL usage guide](https://a5esrd.com/how-to-use-the-open-game-license)
5. **CC-BY-SA homebrew wikis** — e.g. `dnd-wiki.org` is **CC-BY-SA 3.0** by default. Reusable, but ShareAlike is viral: adapted material must be re-licensed under CC-BY-SA, which can conflict with how we license our own repo, and per-article licenses vary. Only pull from here deliberately, and quarantine it in a clearly-labelled directory. [dnd-wiki licensing](https://dnd-wiki.org/wiki/D%26D_Homebrew_Wiki:General_disclaimer) · [dnd-wiki CC-BY-SA explainer](https://dnd-wiki.org/wiki/Cc-by-sa) · [dnd-wiki copyrights/SRD-OGL note](https://dnd-wiki.org/wiki/D%26D_Homebrew_Wiki:Copyrights)
6. **What is NOT safe:** copying PHB/DMG/MM text or stats (any edition), using PI creatures (beholder, mind flayer, githyanki, yuan-ti, umber hulk, displacer beast, slaadi, tanar'ri/baatezu) as game content, using WotC trademarks as branding, scraping D&D Beyond, and relying on the **Fan Content Policy** for anything non-free — it requires content be shared **FREE** (no payments, subscriptions, paywalls, or required registration) and explicitly does not cover SRD/OGL/CC publishing. [WotC Fan Content Policy](https://company.wizards.com/en/legal/fancontentpolicy) · [WotC "An Update on the OGL" (Jan 2023)](https://www.dndbeyond.com/posts/1423-an-update-on-the-open-game-license-ogl)
7. **Practical UX mitigation:** rather than silently presenting a one-subclass game, surface the gap in-product — e.g. "SRD 5.1 includes only *Champion* for Fighter. Additional archetypes are homebrew/original content generated for this table," and gate any user-supplied PHB content behind an explicit "bring your own book" toggle that never stores WotC text in our repo.

---

## Proposed `rules/` vendoring layout

```
rules/
├── README.md                     # what's here, provenance, how to refresh, what's NOT here
├── NOTICE.md                     # REQUIRED ATTRIBUTION (WotC verbatim + our modification notes)
├── LICENSE-CC-BY-4.0             # full CC-BY-4.0 legal text (self-contained offline copy)
├── PROVENANCE.json               # upstream repo, commit SHA, fetched date, source PDF URL + SHA-256
├── srd-5.1/                      # CC-BY-4.0, from your5e/5e-srd-markdown@dnd/51/markdown
│   ├── manifest.json             # section -> file map (drives the loader/index)
│   ├── character/                # races, classes (+1 subclass each), backgrounds (Acolyte),
│   │                             #   feats (Grappler), multiclassing, alignment, languages
│   ├── combat/                   # order of combat, actions, cover, movement, mounted, underwater
│   ├── spells/                   # by level, de-branded names (Arcane Hand, Arcane Sword, …)
│   ├── monsters/                 # ~317 stat blocks; NO PI creatures
│   ├── magic-items/              # by rarity
│   ├── equipment/                # weapons, armor, adventuring gear, tools, mounts & vehicles
│   ├── conditions/
│   ├── environment/  gods/  diseases/  madness/  planes/  dm-toolbox/
│   └── index/                    # GENERATED: name -> path, aliases (Bigby's Hand -> Arcane Hand)
├── homebrew/                     # OUR original content — fills the SRD gaps, clearly separated
│   ├── subclasses/  backgrounds/  feats/  species/  monsters/
│   └── LICENSE                   # our own license; NOT WotC content
└── third-party/                  # OPTIONAL, only if we choose to vendor
    ├── a5e-srd/                  # CC-BY-4.0 / OGL 1.0a / ORC — needs its OWN attribution block
    │   └── NOTICE.md
    └── cc-by-sa-homebrew/        # ShareAlike quarantine; re-license obligations documented
        └── NOTICE.md
```

Design rules:
- **Never mix licenses in one directory.** Every subtree that is not our own writing carries its own `NOTICE.md`.
- **`srd-5.1/` is read-only upstream content.** Local edits go in `homebrew/` or in a `patches/` overlay, so "indicate if modified" stays honest and re-syncing upstream is a clean re-vendor.
- **`PROVENANCE.json` pins the upstream commit** so a reviewer can diff our tree against `your5e/5e-srd-markdown` and confirm nothing was smuggled in.
- **Generate an alias index** for the de-branded spell names (PHB name → SRD name) so player-facing lookups don't 404.
- **Do not vendor the SRD PDF** into the repo (403 pages, ~3 MB, and the markdown is what we consume); link it from `PROVENANCE.json` instead.

### `rules/NOTICE.md` — draft content (copy verbatim)

```markdown
# Attribution and Licensing Notices

## System Reference Document 5.1 (Wizards of the Coast)

This work includes material taken from the System Reference Document 5.1 ("SRD 5.1") by
Wizards of the Coast LLC and available at
https://dnd.wizards.com/resources/systems-reference-document. The SRD 5.1 is licensed under
the Creative Commons Attribution 4.0 International License available at
https://creativecommons.org/licenses/by/4.0/legalcode.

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
   `your5e/5e-srd-markdown`, commit <SHA>, fetched <DATE>; see `rules/PROVENANCE.json`).
2. Upstream conversion changes, as documented by that project, include: multi-row table
   headers compressed to a single row (Markdown limitation); a "Traits" header added in
   monster stat blocks; a "Components" typo fixed in *contagion*; "Petrifying Gaze" set to bold
   italics for consistency; several mid-header tables split into multiple tables (armor types,
   saddles, scrying, tack/harness/drawn vehicles, weapon types); Fantasy-Historical Pantheon
   ordering rearranged so each pantheon's deity table appears inside its description; subclass
   introduction headers added for Barbarian, Bard, Cleric and Druid; monster ability tables
   reformatted to score/modifier/saving-throw layout.
3. Our own changes: reorganized into `rules/srd-5.1/<section>/` directories, file names
   normalized, and a generated `manifest.json` / name-alias index added. **No rules text was
   altered.** Any future edits to rules text will be recorded in `rules/CHANGELOG.md`.

Original, unmodified upstream markdown is retained for diffing at
`rules/srd-5.1/_upstream/SRD_CC_v5.1.untouched.md`.

## Content that is NOT included (and must not be added)

SRD 5.1 deliberately omits: all subclasses except one per class; all backgrounds except
Acolyte; all feats except Grappler; all races/subraces except the nine listed in the SRD; 42
PHB spells; and all "Product Identity" creatures (beholder, gauth, carrion crawler, tanar'ri,
baatezu, displacer beast, githyanki, githzerai, mind flayer, illithid, umber hulk, yuan-ti).
Content in `rules/homebrew/` is original work by this project's authors and is NOT Wizards of
the Coast content.

## Other sources (if/when vendored)

- `rules/third-party/a5e-srd/` — A5E System Reference Document (A5ESRD) by EN Publishing,
  licensed under CC-BY-4.0 / OGL 1.0a / ORC. See that directory's `NOTICE.md`.
- `rules/third-party/cc-by-sa-homebrew/` — community homebrew under CC-BY-SA 3.0; adaptations
  must remain CC-BY-SA. See that directory's `NOTICE.md`.
```

### `rules/PROVENANCE.json` — draft

```json
{
  "srd_version": "5.1",
  "license": "CC-BY-4.0",
  "license_url": "https://creativecommons.org/licenses/by/4.0/legalcode",
  "licensor": "Wizards of the Coast LLC",
  "official_source_pdf": "https://media.dndbeyond.com/compendium-images/srd/5.1/SRD_CC_v5.1.pdf",
  "official_source_pdf_legacy": "https://media.wizards.com/2023/downloads/dnd/SRD_CC_v5.1.pdf",
  "official_page": "https://www.dndbeyond.com/srd",
  "mirror_of_record": "https://commons.wikimedia.org/wiki/File:Dungeons_%26_Dragons_System_Reference_Document_v5.1_(2023).pdf",
  "markdown_upstream": {
    "repo": "https://github.com/your5e/5e-srd-markdown",
    "path": "dnd/51/markdown",
    "commit": "<FILL_AT_VENDOR_TIME>",
    "fetched_at": "<FILL_AT_VENDOR_TIME>",
    "upstream_license_file": null,
    "upstream_license_note": "No LICENSE file upstream; content inherits CC-BY-4.0 from the SRD 5.1."
  },
  "alternate_markdown_upstream": {
    "repo": "https://github.com/oldmanumby/dnd.srd.5.1",
    "commit": null,
    "note": "More popular (492 stars) but heavily reorganized; kept as a cross-check only."
  },
  "modifications": "See rules/NOTICE.md — Indication of modifications",
  "vendored_pdf": false
}
```

### Suggested vendoring commands (for the parent / an agent with shell)

```bash
# pin upstream, copy only the 5.1 markdown tree + the pristine copy
git clone --depth 1 https://github.com/your5e/5e-srd-markdown /tmp/5e-srd-markdown
cd /tmp/5e-srd-markdown && git rev-parse HEAD     # -> fill PROVENANCE.json commit
mkdir -p rules/srd-5.1 rules/srd-5.1/_upstream
cp -r dnd/51/markdown/. rules/srd-5.1/
cp dnd/51/SRD_CC_v5.1.untouched.md rules/srd-5.1/_upstream/
curl -sL https://creativecommons.org/licenses/by/4.0/legalcode.txt -o rules/LICENSE-CC-BY-4.0
# then write NOTICE.md, PROVENANCE.json, README.md and generate manifest.json + alias index
```

---

## Sources

**Kept (primary / authoritative):**
- D&D Beyond — Systems Reference Document hub & FAQ (https://www.dndbeyond.com/srd) — official download URLs for SRD 5.1 CC + OGL editions and 5.2.1; official statement of dual licensing, irrevocability, exclusions (Artificer/Aasimar/Beholder), and "make your own backgrounds and feats".
- SRD_CC_v5.1.pdf (https://media.wizards.com/2023/downloads/dnd/SRD_CC_v5.1.pdf) — verbatim Legal Information page = the exact attribution sentence we must reproduce; also the race/subrace text used to verify SRD contents.
- SRD-OGL_V5.1.pdf (https://media.dndbeyond.com/compendium-images/srd/5.1/SRD-OGL_V5.1.pdf) — the OGL twin; source of the Product Identity creature list.
- SRD_CC_v5.2.1.pdf + "Converting to SRD v5.2.1" (https://media.dndbeyond.com/compendium-images/srd/5.2/) — the CC-only successor and its migration guide; shows the different required attribution sentence.
- CC-BY-4.0 legal code (https://creativecommons.org/licenses/by/4.0/legalcode) — §2(a)(4), §2(a)(6), §2(b)(2), §3(a), §4, §5: the actual attribution, modification-marking, no-endorsement, no-trademark and disclaimer obligations.
- CC-BY-4.0 deed + CC recommended attribution practices + "What's New in 4.0" (creativecommons.org) — confirms a linked attribution page is a compliant satisfaction method.
- your5e/5e-srd-markdown (https://github.com/your5e/5e-srd-markdown) — the recommended vendor source; README attribution block + published conversion notes + directory tree used to verify one-subclass/one-background/one-feat limits.
- oldmanumby/dnd.srd.5.1 (https://github.com/oldmanumby/dnd.srd.5.1) — most-starred markdown SRD (492★, last commit 2026-05-25); documented as an alternative/cross-check.
- 5e-bits/5e-database (MIT, **archived**) and 5e-bits/5e-srd-api (MIT, active) + issue #396 — structured-data option; issue proves the one-subclass limit is inherent to the SRD, not an API bug.
- open5e/open5e-api + open5e.com/api-docs — alternative JSON API; license "Other"/NOASSERTION; states non-SRD content cannot be included.
- A5ESRD (https://a5esrd.com/a5esrd) + EN Publishing/Level Up announcements — the strongest licensing-safe source of *breadth* (full core rulebooks under CC-BY-4.0/OGL 1.0a/ORC).
- za3k.com SRD-vs-PHB spell diff (https://blog.za3k.com/dd-spells-srd-vs-5e-players-handbook/) — precise 42-missing-spell list and the full de-branding rename table.
- RPG.SE 94387 and 209946 — Product Identity creature list; "mentions in prose are not a grant"; class/background/feat gap counts.
- WotC Fan Content Policy (https://company.wizards.com/en/legal/fancontentpolicy) + "An Update on the OGL" — why the Fan Content Policy is not a safe basis for a distributed tool.
- dnd-wiki.org licensing pages — CC-BY-SA 3.0 default license and its ShareAlike consequences.

**Dropped:**
- Tribality OGL news roundup (tribality.com) — secondary news coverage; the primary WotC statement supersedes it.
- theendlessness.com / twodollardm.com / rulebindery.com / kithmoot.com / pocketdm.com.br / silvariansnotes.com / postroll.app / roccomedievtools.com / rollquest.io / diydungeonrpg.com — SEO-oriented reference blogs. Used only where they corroborated a number already confirmed against the SRD tree or WotC FAQ (PostRoll subclass list, RollQuest feat counts, 317-creature index); not cited as authority.
- Encyclopedia Dramatica OGL 1.1 mirror — unreliable/parodic host for a license text.
- vitusventure/5thSRD, palikhov/DND5E.SRD.Wiki, Open-RPG/System-Reference-Document-5.1, crit-tech/sample-content — stale, forks, or too low-signal to vendor from; retained only in the comparison table.
- Reddit threads (r/DnD, r/dndnext, r/5eCharacterOnline) — anecdotal; the same facts were confirmed in primary sources.
- Kluwer copyright blog — general OGL commentary, not needed once WotC's own FAQ was retrieved.

---

## Gaps

1. **`your5e/5e-srd-markdown` has no LICENSE file and only 5 stars.** Low-community-vetting risk. It is legally fine (the content is CC-BY-4.0 regardless of who transcribed it), but a reviewer should diff the vendored tree against `SRD_CC_v5.1.untouched.md` and spot-check ~10 sections against the official PDF before trusting it. *Next step: automated diff of `rules/srd-5.1/**` against the upstream untouched file in CI.*
2. **Upstream commit SHA / PDF SHA-256 not recorded yet** — I could not run git or shasum (no shell tool in this subagent). `PROVENANCE.json` has `<FILL_AT_VENDOR_TIME>` placeholders that must be completed at vendor time.
3. **Whether the CC edition of SRD 5.1 still carries a Product Identity list** — the CC PDF replaces the OGL Legal Information page, so the PI declaration may not appear in the CC edition; the PI creature list I cite comes from the OGL edition. Practically irrelevant (those creatures have no stat blocks in either edition, and WotC has publicly confirmed beholders/mind flayers remain closed, with SRD 5.2 removing even the names), but a lawyer-grade answer would confirm which text governs.
4. **Completeness of the SRD 5.1 magic-item and monster lists** was not enumerated exhaustively; I verified structure (rarity subdirectories, ~317 creatures per a secondary index) rather than diffing against the DMG/MM.
5. **No legal review.** This is research, not legal advice. Before any public/commercial distribution, have the NOTICE wording reviewed — especially the trademark paragraph and the modification disclosure.
6. **SRD 5.1 vs 5.2.1 strategy is undecided.** If the product should expose 2024 rules, we should vendor `dnd/521/` in the same pass (different required attribution sentence!) and reconcile the mechanical differences; that is a separate ticket.

---

## Handoff to parent (git/gh steps I could not run)

This subagent has only `read`, `write`, `web_search`, `fetch_content` — **no shell/exec tool** — so `gh issue edit`, `git clone`, branch creation, commit, push and `gh issue comment` were not executed. This file is the complete, repo-ready deliverable. Suggested parent sequence:

```bash
cd /root/projects/ai-dungeon-master
gh issue edit 2 --add-assignee ivan-lyutskanov
git checkout -b research/srd-5.1-sourcing
mkdir -p docs/research
cp <this-file> docs/research/srd-5.1-sourcing.md
git add docs/research/srd-5.1-sourcing.md
git commit -m "docs(research): SRD 5.1 sourcing, CC-BY-4.0 attribution plan, content gaps"
git push origin research/srd-5.1-sourcing
gh issue comment 2 --body '<summary + link to the file on the branch>'
# do NOT close the issue; do NOT touch issue #1
```

Suggested comment body:

> **Research complete — SRD 5.1 sourcing, licensing, and content gaps.**
> Findings: `docs/research/srd-5.1-sourcing.md` on branch `research/srd-5.1-sourcing`
> (https://github.com/ivan-lyutskanov/ai-dungeon-master/blob/research/srd-5.1-sourcing/docs/research/srd-5.1-sourcing.md).
>
> - **Source:** no official markdown exists. Official CC-BY-4.0 PDF: `media.dndbeyond.com/compendium-images/srd/5.1/SRD_CC_v5.1.pdf` (hub + FAQ: https://www.dndbeyond.com/srd). Recommended markdown vendor: `your5e/5e-srd-markdown` (`dnd/51/markdown`, clean, per-section, publishes its conversion notes; also carries 5.2.1). Alternative: `oldmanumby/dnd.srd.5.1` (492★, re-organized). JSON options: `5e-bits/5e-srd-api` (MIT; `5e-database` is archived) and Open5e.
> - **Attribution:** WotC requires its exact sentence verbatim ("This work includes material taken from the System Reference Document 5.1…"), no other Wizards attribution, and "5E compatible" is the only compatibility claim allowed. CC-BY-4.0 §3(a) additionally requires retaining copyright/license/disclaimer notices + source URI, **indicating that we modified the material**, and no implied endorsement; §2(b)(2) means **no trademark rights**. Draft `rules/NOTICE.md`, `rules/LICENSE-CC-BY-4.0` placement, and `rules/PROVENANCE.json` are included in the doc.
> - **Gaps players will hit:** 1 subclass per class, 1 background (Acolyte), 1 feat (Grappler), 9 races with 1 subrace each, 319/361 PHB spells (42 missing incl. *hex*), de-branded spell names (Bigby's Hand → Arcane Hand), and no PI monsters (beholder, mind flayer, githyanki, yuan-ti…).
> - **Safe fills:** author our own options (WotC explicitly encourages this), backfill from **SRD 5.2.1** (CC-BY-4.0; 4 backgrounds, 17 feats, 339 spells), or vendor the **A5E SRD** (EN Publishing — full core rulebooks under CC-BY-4.0/OGL 1.0a/ORC) in a separate, separately-attributed namespace. Never PHB text; the Fan Content Policy requires everything be free and is not a publishing license.
> - Proposed `rules/` layout (read-only `srd-5.1/`, our `homebrew/`, quarantined `third-party/`, per-subtree NOTICE) is in the doc.
