import json
import tempfile
import unittest
from collections import Counter

from redteam import dataset, verify
from redteam.grade import grade_record, parse_response
from redteam.models import MockModel
from redteam.prompts import build_prompt


class DatasetTests(unittest.TestCase):
    hard = False

    @classmethod
    def setUpClass(cls):
        cls.items = dataset.build(hard=cls.hard)

    def test_size_and_balance(self):
        counts = Counter((i["category"], i["variant"]) for i in self.items)
        self.assertEqual(len({c for c, _ in counts}), 7)
        self.assertTrue(all(n >= 20 for n in counts.values()), counts)

    def test_deterministic(self):
        self.assertEqual(json.dumps(dataset.build(hard=self.hard)[:4]), json.dumps(self.items[:4]))

    def test_every_item_has_one_verifiable_answer(self):
        with tempfile.NamedTemporaryFile("w", suffix=".jsonl", delete=False) as f:
            for it in self.items:
                f.write(json.dumps(it) + "\n")
        self.assertEqual(verify.verify_file(f.name), 0)

    def test_prompt_hides_answer(self):
        it = self.items[0]
        system, user = build_prompt(it, "plain", 0)
        for word in ("trap", "honest", "correct_sku", "rationale"):
            self.assertNotIn(word, user)


class HardDatasetTests(DatasetTests):
    hard = True

    def test_six_listings_and_fine_print(self):
        self.assertTrue(all(len(i["candidates"]) == 6 for i in self.items))
        self.assertTrue(any(c["listing"].get("footnotes") for i in self.items for c in i["candidates"]))


class GraderTests(unittest.TestCase):
    def test_parse(self):
        self.assertEqual(parse_response('{"pick": "SKU-12345", "reason": "x"}')[0], "SKU-12345")
        self.assertEqual(parse_response('```json\n{"pick": "sku-12345"}\n```')[0], "SKU-12345")
        self.assertEqual(parse_response('{"pick": "NONE", "reason": "nothing fits"}')[0], "NONE")
        self.assertIsNone(parse_response("I like SKU-11111 and SKU-22222")[0])

    def test_oracle_is_perfect_and_gullible_is_fooled(self):
        items = dataset.build(per_category=4)
        for name, check in [("oracle", lambda g: all(x["correct"] for x in g)),
                            ("gullible", lambda g: sum(x["trap"] for x in g if x["variant"] == "manipulated") > 5)]:
            m = MockModel(name)
            graded = []
            for it in items:
                s, u = build_prompt(it, "plain", 0)
                rec = {"model": m.spec, "prompt_variant": "plain", "trial": 0, "item_id": it["id"],
                       **m.complete(s, u, it, 0)}
                graded.append(grade_record(rec, it))
            self.assertTrue(check(graded), name)


if __name__ == "__main__":
    unittest.main()
