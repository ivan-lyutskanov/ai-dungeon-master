#!/usr/bin/env python3
"""Tests for scripts/export-character-sheet.py (#19 + the precision fix + the
HTML/WeasyPrint renderer).

Run:  python3 -m unittest discover -s scripts/tests -t scripts/tests
      (from the repo root; or -s/-t with absolute paths from anywhere)

Derivation and HTML-content tests are Python 3 stdlib only. The render
smoke test skips itself when weasyprint is not installed (optional feature
— bootstrap via /setup): a plain checkout still runs everything else.
No test writes inside the repo — render output goes to a TemporaryDirectory.
"""
import importlib.util
import io
import re
import tempfile
import unittest
from contextlib import redirect_stderr
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent.parent
_SCRIPT = REPO / "scripts" / "export-character-sheet.py"
_spec = importlib.util.spec_from_file_location("export_character_sheet", _SCRIPT)
ecs = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ecs)

HAVE_WEASY = importlib.util.find_spec("weasyprint") is not None  # render test needs the optional feature

_SHEETS = REPO / "ledger" / "campaigns" / "the-forgotten-shore" / "characters"


def load_sheet(slug):
    meta, body = ecs._ledger.load(_SHEETS / f"{slug}.md")
    return meta, body


def build_html(meta, body):
    """The complete sheet document (same plumbing render() uses)."""
    return ecs.build_sheet_html(meta, body)[0]


MIRAEL, _ = load_sheet("mirael-dawnwhisper")   # cleric 2, life domain, high elf, acolyte
THORN, _ = load_sheet("thorn-ironheart")       # fighter 2, champion, hill dwarf, soldier


class ClassProgressionTest(unittest.TestCase):
    """class_progression(): the class table row(s) up to the sheet's level."""

    def test_features_accumulate_over_levels(self):
        prog = ecs.class_progression({"class": "fighter", "level": 2})
        self.assertEqual(prog["features"],
                         ["Fighting Style", "Second Wind", "Action Surge (one use)"])

    def test_level_filter_excludes_later_features(self):
        prog = ecs.class_progression({"class": "fighter", "level": 1})
        self.assertNotIn("Action Surge (one use)", prog["features"])

    def test_cleric_caster_columns(self):
        prog = ecs.class_progression({"class": "cleric", "level": 2})
        self.assertIn("Spellcasting", prog["features"])
        self.assertEqual(prog["cantrips_known"], 3)
        self.assertEqual(prog["slots"], {1: 3})

    def test_warlock_pact_magic_slots_keyed_by_slot_level(self):
        prog = ecs.class_progression({"class": "warlock", "level": 3})
        self.assertEqual(prog["slots"], {2: 2})
        self.assertEqual(prog["cantrips_known"], 2)

    def test_extra_columns_before_features(self):
        # monk carries Martial Arts/Ki Points before Features; rogue before/after
        self.assertIn("Unarmored Defense", ecs.class_progression({"class": "monk", "level": 1})["features"])
        self.assertIn("Sneak Attack", ecs.class_progression({"class": "rogue", "level": 1})["features"])

    def test_degrades_to_none(self):
        self.assertIsNone(ecs.class_progression({"class": "bardrock", "level": 3}))
        self.assertIsNone(ecs.class_progression({"class": "cleric", "level": "x"}))
        self.assertIsNone(ecs.class_progression({"class": "cleric", "level": 21}))


class SubclassTest(unittest.TestCase):
    """Chosen-subclass features level-gated by their own SRD text."""

    def test_life_domain_features_at_level_2(self):
        sub = ecs.subclass_data({"class": "cleric", "domain": "life", "level": 2})
        self.assertEqual(sub["heading"], "Life Domain")
        names = [name for name, lvl, body in sub["features"]]
        self.assertIn("Bonus Proficiency", names)
        self.assertIn("Channel Divinity: Preserve Life", names)
        self.assertNotIn("Blessed Healer", names)      # 6th level
        self.assertNotIn("Supreme Healing", names)     # 17th level

    def test_champion_level_gating(self):
        self.assertEqual(ecs.subclass_data({"class": "fighter", "archetype": "champion",
                                           "level": 2})["features"], [])
        names = [name for name, lvl, body in
                 ecs.subclass_data({"class": "fighter", "archetype": "champion", "level": 3})["features"]]
        self.assertEqual(names, ["Improved Critical"])

    def test_domain_spells_level_gated_and_always_prepared(self):
        sub = ecs.subclass_data({"class": "cleric", "domain": "life", "level": 2})
        self.assertEqual(sub["spells"], ["Bless", "Cure Wounds"])
        sub = ecs.subclass_data({"class": "cleric", "domain": "life", "level": 5})
        self.assertEqual(sub["spells"], ["Bless", "Cure Wounds",
                                         "Lesser Restoration", "Spiritual Weapon",
                                         "Beacon of Hope", "Revivify"])

    def test_unknown_or_missing_subclass_degrades(self):
        self.assertEqual(ecs.subclass_data({"class": "cleric", "domain": "pasta", "level": 2}), {})
        self.assertEqual(ecs.subclass_data({"class": "cleric", "level": 2}), {})

    def test_word_boundary_matching(self):
        # 'land' finds 'Circle of the Land', 'evocation' finds 'School of Evocation'
        self.assertEqual(ecs.subclass_data({"class": "druid", "domain": "land", "level": 3})["heading"],
                         "Circle of the Land")
        self.assertEqual(ecs.subclass_data({"class": "wizard", "archetype": "evocation", "level": 2})["heading"],
                         "School of Evocation")


class RaceTraitsTest(unittest.TestCase):
    """Racial traits from the vendored race file, flavor traits skipped."""

    def test_high_elf(self):
        traits, race = ecs.race_trait_blocks({"race": "high elf"})
        names = [n for n, b, r in traits]
        for expected in ("Darkvision", "Keen Senses", "Fey Ancestry", "Trance",
                        "Elf Weapon Training", "Cantrip"):
            self.assertIn(expected, names)
        for flavor in ("Ability Score Increase", "Age", "Alignment", "Size",
                       "Speed", "Languages"):
            self.assertNotIn(flavor, names)
        self.assertTrue(all(b for n, b, r in traits))

    def test_hill_dwarf(self):
        traits, _ = ecs.race_trait_blocks({"race": "hill dwarf"})
        names = [n for n, b, r in traits]
        self.assertIn("Dwarven Toughness", names)
        self.assertIn("Stonecunning", names)

    def test_unknown_race_degrades(self):
        self.assertEqual(ecs.race_trait_blocks({"race": "mars rat"})[0], [])


class BackgroundFeatureTest(unittest.TestCase):

    def test_acolyte_resolves(self):
        bg, label, body, rel = ecs.background_feature({"background": "acolyte"})
        self.assertEqual(label, "Shelter of the Faithful")
        self.assertIn("free healing", body)
        self.assertEqual(rel, "Backgrounds/Acolyte.md")

    def test_unvendored_background_surfaces_as_gap(self):
        bg, label, body, rel = ecs.background_feature({"background": "soldier"})
        self.assertIsNone(body)
        self.assertIsNone(rel)
        self.assertEqual(label, "Background feature: soldier")


class SectionBodyTest(unittest.TestCase):
    """_section_body: full rule text including deeper subsections; the
    background '## Feature:' heading matches."""

    CLERIC = (ecs.RULES / "srd-5.1" / "Classes" / "Cleric" / "Cleric.md").read_text()

    def test_class_feature_includes_subsections(self):
        body = ecs._section_body(self.CLERIC, "spellcasting")
        self.assertIn("you know three cantrips", body)
        self.assertIn("Ritual Casting", body)

    def test_channel_divinity_carries_turn_undead(self):
        body = ecs._section_body(self.CLERIC, "channel divinity")
        self.assertIn("Turn Undead", body)

    def test_background_feature_heading(self):
        acolyte = (ecs.RULES / "srd-5.1" / "Backgrounds" / "Acolyte.md").read_text()
        body = ecs._section_body(acolyte, "shelter of the faithful")
        self.assertIsNotNone(body)
        self.assertIn("free healing", body)


class CollectFeaturesTest(unittest.TestCase):
    """The merged plan: recorded wins, derived fills the gaps."""

    INDEX = ecs.load_rules_index()

    def groups(self, meta):
        prog = ecs.class_progression(meta)
        sub = ecs.subclass_data(meta, prog)
        return ecs.collect_features(meta, self.INDEX, prog, sub)

    def labels(self, meta):
        return [b[0] for _, blocks in self.groups(meta) for b in blocks]

    def test_thorn_gains_missing_action_surge(self):
        labels = self.labels(THORN)
        self.assertIn("Action Surge (one use)", labels)
        # recorded specifics win — no duplicates of what the sheet already carries
        self.assertIn("second wind (1/rest)", labels)
        self.assertNotIn("Second Wind", labels)
        self.assertIn("dwarven resilience", labels)
        self.assertNotIn("Dwarven Resilience", labels)

    def test_mirael_gains_class_domain_race_background(self):
        labels = self.labels(MIRAEL)
        for expected in ("Spellcasting", "Divine Domain", "Channel Divinity (1/rest)",
                         "Life Domain Spells", "Bonus Proficiency", "Darkvision",
                         "Shelter of the Faithful"):
            self.assertIn(expected, labels)
        # recorded 'disciple of life' covers the derived duplicate
        self.assertNotIn("Disciple of Life", labels)
        self.assertIn("disciple of life", labels)

    def test_groups_are_titled_by_origin(self):
        titles = [t for t, _ in self.groups(THORN)]
        self.assertEqual(titles, ["Features recorded on the sheet",
                                  "Class features — Fighter 2 (SRD class table)",
                                  "Racial traits — hill dwarf",
                                  "Background — soldier"])

    def test_unvendored_background_renders_as_explicit_gap(self):
        for _, blocks in self.groups(THORN):
            for label, detail, source in blocks:
                if label == "Background feature: soldier":
                    self.assertIsNone(detail)
                    self.assertIn("not in the vendored SRD", source)
                    return
        self.fail("soldier gap block missing")


class SpellListTest(unittest.TestCase):
    """spell_list(): recorded data plus SRD-derived slots/DC/attack/bonus
    spells/feature cantrips, with gaps reported as warnings."""

    INDEX = ecs.load_rules_index()

    def lists(self, meta):
        prog = ecs.class_progression(meta)
        sub = ecs.subclass_data(meta, prog)
        return ecs.spell_list(meta, self.INDEX, prog, sub)

    def test_recorded_sheet_unchanged(self):
        lists = self.lists(MIRAEL)
        self.assertEqual(lists["cantrips"], ["sacred flame", "thaumaturgy"])
        self.assertIn("guiding bolt", lists["spells"])
        self.assertEqual(lists["dc"], 13)
        self.assertEqual(lists["slots"], {1: 3})
        self.assertFalse(any(lists["derived"].values()))
        # domain spells already on the prepared list are not duplicated
        self.assertEqual(lists["bonus_spells"], [])
        # the sheet records 2 of 3 known cantrips — surfaced, never hidden
        self.assertTrue(any("cantrips" in w for w in lists["warnings"]))

    def test_ranger_ability(self):
        self.assertEqual(ecs.spellcasting_ability({"class": "ranger"}), "Wis")

    def test_feature_cantrip_lands_in_the_table(self):
        ranger = {"class": "ranger", "level": 2, "race": "high elf",
                  "abilities": {"wis": 14}, "proficiency_bonus": 2,
                  "features": ["high elf cantrip: light"]}
        lists = self.lists(ranger)
        self.assertEqual(lists["feature_cantrips"], ["light"])
        self.assertIn("light", lists["cantrips"])

    def test_unrecorded_slots_dc_attack_derived(self):
        flat = {"class": "cleric", "level": 2, "domain": "life",
                "abilities": {"wis": 16}, "proficiency_bonus": 2,
                "cantrips": ["sacred flame"], "spells_prepared": ["healing word"]}
        lists = self.lists(flat)
        self.assertEqual(lists["slots"], {1: 3})
        self.assertEqual(lists["dc"], 13)
        self.assertEqual(lists["attack"], 5)
        self.assertTrue(all(lists["derived"].values()))
        self.assertEqual(lists["bonus_spells"], ["Bless", "Cure Wounds"])

    def test_caster_without_spells_warns(self):
        lists = self.lists({"class": "wizard", "level": 1, "abilities": {"int": 16},
                            "proficiency_bonus": 2, "features": []})
        self.assertTrue(any("no spells are recorded" in w for w in lists["warnings"]))

    def test_non_caster_without_spells_stays_silent(self):
        lists = self.lists({"class": "fighter", "level": 2, "features": []})
        self.assertEqual(lists["warnings"], [])


@unittest.skipUnless(HAVE_WEASY, "weasyprint not installed (optional feature — /setup)")
class RenderSmokeTest(unittest.TestCase):
    """End-to-end render of the worked-example sheets."""

    def test_render_both_sample_characters(self):
        for slug, meta in (("mirael-dawnwhisper", MIRAEL), ("thorn-ironheart", THORN)):
            with tempfile.TemporaryDirectory() as tmp:
                out = Path(tmp) / f"{slug}.pdf"
                err = io.StringIO()
                with redirect_stderr(err):
                    pages = ecs.render(meta, load_sheet(slug)[1], out)
                self.assertTrue(out.exists() and out.stat().st_size > 1000)
                self.assertEqual(out.read_bytes()[:5], b"%PDF-")
                self.assertGreaterEqual(pages, 2, f"{slug}: expected a details page")


class SheetHtmlTest(unittest.TestCase):
    """The built HTML carries the official form: three columns, the identity
    header, abilities/saves/skills with computed modifiers, combat stats, the
    spells page for casters, details resolved from the vendored SRD — and
    never the DM notes. Stdlib only, always runs."""

    @classmethod
    def setUpClass(cls):
        cls.mirael = build_html(MIRAEL, load_sheet("mirael-dawnwhisper")[1])
        cls.thorn = build_html(THORN, load_sheet("thorn-ironheart")[1])

    def test_three_column_form_and_header(self):
        h = self.mirael
        self.assertIn("Mirael Dawnwhisper", h)
        self.assertIn("Level 2 Cleric \u00b7 Life Domain", h)
        self.assertEqual(h.count('<section class="cs-col">'), 3)
        for label in ("Race", "Background", "Alignment", "Player", "XP / status"):
            self.assertIn(f">{label}</b>", h)

    def test_abilities_saves_skills_computed(self):
        h = self.mirael
        for key, score, mod in (("STR", 8, "-1"), ("DEX", 13, "+1"), ("WIS", 16, "+3")):
            self.assertIn(f">{key}</b>", h)
            self.assertIn(f'<span class="cs-score">{score}</span>', h)
        # all 18 skills with computed modifiers; proficient ones marked
        for name, _ in ecs.SKILLS:
            self.assertRegex(h, re.escape(name) + r"<")
        self.assertIn(">Wisdom<span class=\"cs-leader\"></span><span class=\"cs-val\">+5</span>", h)
        self.assertIn(">Insight<span", h)
        self.assertEqual(h.count('cs-prof y'), 3 + 2)  # 3 skills + wis/cha saves
        self.assertIn(">Religion<span", h)

    def test_combat_and_equipment(self):
        h = self.thorn
        self.assertIn(">Armor class</b><span class=\"cs-big\">18</span>", h)
        self.assertIn(">Hit points</b><span class=\"cs-big\">14/20</span>", h)
        self.assertIn("1d8+3 bludgeoning \u00b7 versatile 1d10+3", h)  # damage + notes
        self.assertIn("chain mail", h)
        self.assertIn("gp", h)                        # coin line

    def test_prose_present_but_dm_notes_never(self):
        h = self.mirael
        self.assertIn("hums when someone lies near water", h)
        self.assertIn(">Bond</span>", h)
        self.assertIn(">Ideal</span>", h)
        self.assertIn(">Flaw</span>", h)
        # the DM-notes paragraph must never reach the sheet
        self.assertNotIn("prisoner, not a treasure", h)
        self.assertNotIn("Notes for the DM", h)

    def test_ledger_text_is_escaped(self):
        # Mirael's appearance carries straight quotes; they must arrive
        # escaped, and no ledger string may open a tag
        h = self.mirael
        self.assertIn("&quot;hums when someone lies near water.&quot;", h)
        self.assertNotIn("<script", h)

    def test_spells_page_for_caster_only(self):
        h = self.mirael
        self.assertIn("Spellcasting", h)
        self.assertIn(">Spell save DC</b><span class=\"cs-big\">13</span>", h)
        self.assertIn(">Spell attack bonus</b><span class=\"cs-big\">+5</span>", h)
        self.assertIn("1st-level slots", h)
        self.assertIn(">3 slots</span>", h)
        for spell in ("Sacred Flame", "Guiding Bolt", "Bless", "Cure Wounds"):
            self.assertIn(spell, h)
        # official spell columns
        for col in ("Casting time", "Components", "Duration"):
            self.assertIn(f">{col}</th>", h)
        # Thorn is a fighter: no spellcasting page
        self.assertNotIn("Spellcasting", self.thorn)

    def test_features_list_and_details_resolved_from_srd(self):
        h = self.mirael
        self.assertIn("Features &amp; traits", h)
        self.assertIn("full rule text follows on the details pages", h)
        self.assertIn("Features &amp; abilities", h)
        self.assertIn("Shelter of the Faithful", h)
        # run-time SRD rule text (Cleric Spellcasting), not a hardcoded copy
        self.assertIn("you know three cantrips", h)
        # unresolvable content surfaces as an explicit gap, never hides
        self.assertIn("not in the vendored SRD", self.thorn)
        # derivation groups titled by origin
        for title in ("Class features", "Racial traits", "Background"):
            self.assertIn(title, self.thorn)

    def test_pages_are_separate_page_sections(self):
        h = self.mirael
        self.assertEqual(h.count('<section class="page">'), 3)  # form + spells + details
        self.assertEqual(self.thorn.count('<section class="page">'), 2)  # form + details


class RegistryTest(unittest.TestCase):
    """The pdf-character-sheets registry entry requires weasyprint (not
    fpdf2), the exporter agrees, and the check command the setup skill
    substitutes actually tests the import."""

    REGISTRY = (REPO / "docs" / "setup" / "requirements-registry.md").read_text()

    def test_registry_requires_weasyprint(self):
        block = self.REGISTRY.split("### Feature: pdf-character-sheets")[1].split("###")[0]
        self.assertIn("id: weasyprint", block)
        self.assertIn("import weasyprint", block)
        self.assertIn("Pango", block)          # the system prerequisite is named
        self.assertNotIn("fpdf", block)

    def test_exporter_uses_weasyprint_only(self):
        src = _SCRIPT.read_text()
        self.assertNotIn("fpdf", src)
        self.assertIn("weasyprint", src)

    def test_docs_agree(self):
        self.assertNotIn("fpdf2", (REPO / "README.md").read_text())
        self.assertNotIn("fpdf2", (REPO / "AGENTS.md").read_text())

    @unittest.skipUnless(HAVE_WEASY, "weasyprint not installed (optional feature — /setup)")
    def test_check_command_proves_import(self):
        block = self.REGISTRY.split("### Feature: pdf-character-sheets")[1].split("###")[0]
        m = re.search(r"check: \"?(.+?)\"?\n", block)
        cmd = m.group(1).replace("{python}",
                                 ".venv/bin/python" if (REPO / ".venv").exists() else "python3")
        import subprocess
        self.assertEqual(subprocess.run(cmd, shell=True, cwd=REPO).returncode, 0)


if __name__ == "__main__":
    unittest.main()
