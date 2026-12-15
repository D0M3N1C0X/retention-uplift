"""The confirmatory wave, the model card and the brief: arithmetic, consistency with the report, the PDF's source."""

from __future__ import annotations

import hashlib
import json
import unittest

from retention_uplift import brief, followup, model_card
from retention_uplift.simulate import ROOT, load_snapshot


class TestFollowup(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.org = load_snapshot()
        cls.chosen, cls.first = followup.chosen_by_rule()

    def test_rule_picks_a_fifth_of_the_organisation(self):
        self.assertEqual(sum(self.chosen), round(len(self.org) * followup.SHARE))
        self.assertEqual(self.first["n"], sum(self.chosen))

    def test_full_take_up_makes_offer_and_receipt_the_same(self):
        w = followup.one_wave(self.chosen, 1, take_up=1.0, org=self.org)
        self.assertEqual(w["take_up"], 1.0)
        self.assertAlmostEqual(w["itt"], w["complier_effect"])

    def test_nobody_taking_it_up_means_nobody_offered_is_treated(self):
        w = followup.one_wave(self.chosen, 1, take_up=0.0, org=self.org)
        self.assertEqual(w["took_up"], 0)
        self.assertIsNone(w["complier_effect"])

    def test_half_of_the_chosen_are_offered(self):
        w = followup.one_wave(self.chosen, 3, org=self.org)
        self.assertEqual(w["offered"], sum(self.chosen) // 2)

    def test_smaller_effects_need_more_people(self):
        self.assertGreater(followup.people_needed(-0.03, 0.27), followup.people_needed(-0.06, 0.27))
        # textbook check: 15% against 10% needs about 683 per arm at 80% power
        self.assertAlmostEqual(followup.people_needed(-0.05, 0.15), 683, delta=2)


class TestWhatIsPublished(unittest.TestCase):
    def test_followup_json_matches_its_own_settings(self):
        fu = json.loads((ROOT / "reports" / "followup.json").read_text(encoding="utf-8"))
        self.assertEqual(fu["first_seed"], followup.FIRST_SEED)
        self.assertEqual(fu["waves"], followup.WAVES)
        self.assertEqual([k["take_up"] for k in fu["by_take_up"]], list(followup.TAKE_UP_RANGE))
        self.assertLess(fu["first_pilot_reading"]["effect"], fu["true_effect_received"])  # it oversells

    def test_model_card_and_brief_are_current(self):
        self.assertEqual((ROOT / "docs" / "model_card.md").read_text(encoding="utf-8"), model_card.build())
        self.assertEqual((ROOT / "deliverables" / "brief.html").read_text(encoding="utf-8"), brief.build())

    def test_pdf_was_rendered_from_this_brief(self):
        recorded = (ROOT / "deliverables" / "brief.pdf.sha256").read_text(encoding="utf-8").split()[0]
        html = (ROOT / "deliverables" / "brief.html").read_bytes()
        self.assertEqual(recorded, hashlib.sha256(html).hexdigest(),
                         "brief.html changed: run tools/render_brief.py to render the PDF again")


if __name__ == "__main__":
    unittest.main()
