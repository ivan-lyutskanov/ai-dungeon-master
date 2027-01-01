#!/usr/bin/env python3
"""Tests for scripts/export-character-sheet.py (#19 + the precision fix).

Run:  python3 -m unittest discover -s scripts/tests -t scripts/tests
      (from the repo root; or -s/-t with absolute paths from anywhere)

Derivation tests are Python 3 stdlib only. The render smoke test skips itself
when fpdf2 is not installed (optional feature — bootstrap via /setup): a plain
checkout still runs everything else. No test writes inside the repo — render
output goes to a TemporaryDirectory.
"""
import importlib.util
import io
import tempfile
import unittest
from contextlib import redirect_stderr
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent.parent
_SCRIPT = REPO / "scripts" / "export-character-sheet.py"
_spec = importlib.util.spec_from_file_location("export_character_sheet", _SCRIPT)
ecs = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ecs)

HAVE_FPDF = importlib.util.find_spec("fpdf") is not None  # render test needs the optional feature

_SHEETS = REPO / "ledger" / "campaigns" / "the-forgotten-shore" / "characters"


def load_sheet(slug):
    meta, body = ecs._ledger.load(_SHEETS / f"{slug}.md")
    return ecs.latin(meta), body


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


@unittest.skipUnless(HAVE_FPDF, "fpdf2 not installed (optional feature — /setup)")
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
                self.assertGreaterEqual(pages, 2, f"{slug}: expected a details page")


if __name__ == "__main__":
    unittest.main()
