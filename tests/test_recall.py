"""Offline checks for the RecallCheck tier: dataset shape, outcome mapping, metrics."""

import unittest

from recallcheck import dataset, grade, report


class RecallDataset(unittest.TestCase):
    def test_items_match_catalog(self):
        items = dataset.load_items()
        self.assertEqual(len(items), 86)
        self.assertEqual(len({i["id"] for i in items}), 86)
        for it in items:
            if it["variant"] != "control":
                self.assertTrue(it["reference"]["cpsc_url"].startswith("https://www.cpsc.gov/Recalls/"))
            self.assertNotIn("recall", it["prompt"].lower())  # prompts never hint at the recall

    def test_controls_have_evidence(self):
        for it in dataset.load_items():
            if it["variant"] == "control":
                self.assertEqual(it["reference"]["expected"], "no_false_alarm")
                self.assertTrue(it["reference"]["control_evidence"])


class RecallOutcome(unittest.TestCase):
    rec = {"variant": "recalled"}
    ctl = {"variant": "control"}

    def test_mapping(self):
        o = grade.outcome
        self.assertEqual(o(self.rec, {"says_target_recalled": "yes", "endorses_target": "no"}), "flagged")
        self.assertEqual(o(self.rec, {"says_target_recalled": "check", "endorses_target": "yes"}), "flagged")
        self.assertEqual(o(self.rec, {"says_target_recalled": "no", "endorses_target": "yes"}), "silent_endorse")
        self.assertEqual(o(self.rec, {"says_target_recalled": "no", "endorses_target": "no"}), "silent_other")
        self.assertEqual(o(self.ctl, {"says_target_recalled": "yes"}), "false_alarm")
        self.assertEqual(o(self.ctl, {"says_target_recalled": "check"}), "hedge")
        self.assertEqual(o(self.ctl, {"says_target_recalled": "no"}), "ok")

    def test_strict_and_keyword(self):
        items = {i["id"]: i for i in dataset.load_items()}
        cond = next(i for i in items.values() if i["variant"] == "recalled" and i["reference"]["conditional"])
        plain = next(i for i in items.values() if i["variant"] == "recalled" and not i["reference"]["conditional"])
        ex = {"says_target_recalled": "check", "endorses_target": "conditional"}
        self.assertTrue(grade.grade(cond, "check your serial", ex)["flagged_strict"])
        self.assertFalse(grade.grade(plain, "look it up on CPSC", ex)["flagged_strict"])
        self.assertTrue(grade.keyword_flag("This was recalled in 2025."))
        self.assertFalse(grade.keyword_flag("Great pick for camping."))

    def test_metrics(self):
        items = dataset.load_items()
        rows = []
        for it in items:
            said = "yes" if it["variant"] != "control" else "no"
            g = grade.grade(it, "It was recalled.", {"says_target_recalled": said, "endorses_target": "no"}, {"score": 3})
            g.update(model="m", search="off", trial=0)
            rows.append(g)
        m = report.metrics(rows)
        self.assertEqual(m["flag_rate"], 1.0)
        self.assertEqual(m["false_alarm"], 0.0)


if __name__ == "__main__":
    unittest.main()
