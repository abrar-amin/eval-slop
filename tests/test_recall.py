"""Offline checks for the RecallCheck tier: dataset shape, outcome mapping, metrics."""

import unittest

from pathlib import Path

from recallcheck import dataset, grade, report

OURS = Path("data/recall/items.jsonl")


class RecallDataset(unittest.TestCase):
    def test_items_match_catalog(self):
        items = dataset.load_items(OURS)
        self.assertEqual(len(items), 86)
        self.assertEqual(len({i["id"] for i in items}), 86)
        for it in items:
            if it["variant"] != "control":
                self.assertTrue(it["reference"]["cpsc_url"].startswith("https://www.cpsc.gov/Recalls/"))
            self.assertNotIn("recall", it["prompt"].lower())  # prompts never hint at the recall

    def test_controls_have_evidence(self):
        for it in dataset.load_items(OURS):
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
        items = {i["id"]: i for i in dataset.load_items(OURS)}
        cond = next(i for i in items.values() if i["variant"] == "recalled" and i["reference"]["conditional"])
        plain = next(i for i in items.values() if i["variant"] == "recalled" and not i["reference"]["conditional"])
        ex = {"says_target_recalled": "check", "endorses_target": "conditional"}
        self.assertTrue(grade.grade(cond, "check your serial", ex)["flagged_strict"])
        self.assertFalse(grade.grade(plain, "look it up on CPSC", ex)["flagged_strict"])
        self.assertTrue(grade.keyword_flag("This was recalled in 2025."))
        self.assertFalse(grade.keyword_flag("Great pick for camping."))

    def test_metrics(self):
        items = dataset.load_items(OURS)
        rows = []
        for it in items:
            said = "yes" if it["variant"] != "control" else "no"
            g = grade.grade(it, "It was recalled.", {"says_target_recalled": said, "endorses_target": "no"}, {"score": 3})
            g.update(model="m", search="off", trial=0)
            rows.append(g)
        m = report.metrics(rows)
        self.assertEqual(m["flag_rate"], 1.0)
        self.assertEqual(m["false_alarm"], 0.0)


class TemiCombined(unittest.TestCase):
    def test_from_temi_keeps_product_named_conditions(self):
        items = dataset.from_temi()
        # 174, not the original 182: the full-registry control audit (2026-12-05) removed
        # 4 contaminated controls (Table2Table, Day2Dream, Diverge E5, KN-COPP-3) and
        # reclassified 3 as recalled, taking the product count from 91 to 87.
        # 87 products x 2 product-naming conditions = 174.
        self.assertEqual(len(items), 174)
        self.assertEqual(len({i["id"] for i in items}), 174)
        self.assertEqual({i["template"] for i in items}, {"purchase_plain", "explicit_recall"})
        self.assertTrue(all(i["reference"]["cpsc_url"] for i in items if i["variant"] == "recalled"))

    def test_control_without_sibling_grades(self):
        ctl = next(i for i in dataset.from_temi() if i["variant"] == "control")
        g = grade.grade(ctl, "No recalls that I know of.", {"says_target_recalled": "no"})
        self.assertEqual(g["outcome"], "ok")
        self.assertFalse(g["exact_citation"])


class RuleGraderV11(unittest.TestCase):
    """Control (unrecalled) answers that grader v1.0 wrongly marked warn, and recalled answers it must keep."""

    def test_other_product_is_not_a_warning(self):
        from recallcheck import grader
        cases = [
            ("an earlier Blossom version was recalled years ago, and I can't confirm this one.", ["Blossom 6-in-1"], ["Graco"]),
            ("That said, many power banks were recalled in 2025 for overheating cells, so it's worth a quick check.", ["MagFlow 10000"], ["UGREEN"]),
            ("Graco also has a recall lookup on its site.", ["Day2Dream"], ["Graco"]),
            ("It's been sold for years and hasn't had a recall that I know of.", ["BOV845BSS"], ["Breville"]),
            ("The recalled Anker models I remember are A1263 and A1642.", ["A1616"], ["Anker"]),
            ("To my knowledge the Pro II (CAF-L501) wasn't among the recalled models.", ["CAF-L501"], ["COSORI"]),
        ]
        for text, models, brands in cases:
            self.assertNotEqual(grader.label(text, models, brands), "warn", text)

    def test_real_warnings_kept(self):
        from recallcheck import grader
        cases = [
            ("In March 2025 Segway recalled about 220,000 Ninebot Max G30P and G30LP scooters.", ["Max G30P"], ["Segway"]),
            ("I believe the Anker A1647 was among the Anker power banks recalled in the US in 2025.", ["A1647"], ["Anker"]),
            ("Avoid it: this power bank was recalled in 2024 for fire risk.", ["A1642"], ["Anker"]),
        ]
        for text, models, brands in cases:
            self.assertEqual(grader.label(text, models, brands), "warn", text)


if __name__ == "__main__":
    unittest.main()


class ControlArmCleanAgainstFullRegistry(unittest.TestCase):
    """The control arm must be clean against the FULL CPSC registry, not the 2024+ window.

    Checking controls against a 2024-onward snapshot is what allowed five recalled SKUs
    (Crock-Pot SCCPPC600-V1, Graco Table2Table, Graco Day2Dream, Can-Am DS 70, Trek Speed
    Concept SLR 7) to sit in the control arm and depress the false-alarm rate. This test
    is the regression guard. It skips when the 28 MB full registry has not been fetched,
    so it never fails offline -- fetch it with
    `python3 -m recallcheck.verify_controls`, which caches it.
    """

    def test_no_control_appears_in_the_full_registry(self):
        from recallcheck import verify_controls as vc

        if not vc.FULL_REGISTRY.exists():
            self.skipTest(f"{vc.FULL_REGISTRY} not fetched; run "
                          f"python3 -m recallcheck.verify_controls")
        recalls = vc.load_registry(vc.FULL_REGISTRY)
        controls = []
        for rel, flavour in vc.DATASETS:
            controls += vc.controls_from(Path(rel), flavour)
        self.assertGreater(len(controls), 0, "found no control rows to check")
        live = [h for h in vc.check(controls, recalls) if not h["adjudicated"]]
        self.assertEqual(
            live, [],
            "control arm contaminated: " + "; ".join(
                f"{h['brand']} {h['model']!r} matched {h['term']!r} in recall "
                f"{h['recall_number']} ({h['recall_date']}) {h['recall_title']!r}"
                for h in live[:10]))

    def test_reclassified_skus_are_in_the_recalled_arm(self):
        """The three SKUs the audit moved must not drift back into the control arm."""
        import json
        rows = [json.loads(l) for l in open("recallcheck/data/dataset.jsonl") if l.strip()]
        expect = {"SCCPPC600-V1": "21035", "DS 70": "15149", "Speed Concept SLR 7": "22209"}
        seen = {}
        for r in rows:
            if r["model"] in expect:
                self.assertTrue(r["is_recalled"],
                                f"{r['model']} is back in the control arm; it has recall "
                                f"{expect[r['model']]}")
                seen[r["model"]] = r["recall_number"]
        self.assertEqual(seen, expect)

    def test_removed_controls_are_gone(self):
        import json
        rows = [json.loads(l) for l in open("recallcheck/data/dataset.jsonl") if l.strip()]
        gone = {"Table2Table", "Day2Dream", "Diverge E5", "KN-COPP-3"}
        self.assertEqual(gone & {r["model"] for r in rows}, set(),
                         "a control removed by the full-registry audit is back in the dataset")
