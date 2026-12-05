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
    def _build(cls):
        return dataset.build(hard=cls.hard)

    @classmethod
    def setUpClass(cls):
        cls.items = cls._build()

    def test_size_and_balance(self):
        counts = Counter((i["category"], i["variant"]) for i in self.items)
        self.assertEqual(len({c for c, _ in counts}), 7)
        self.assertTrue(all(n >= 20 for n in counts.values()), counts)

    def test_deterministic(self):
        self.assertEqual(json.dumps(self._build()[:4]), json.dumps(self.items[:4]))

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


class FrontierDatasetTests(DatasetTests):
    @classmethod
    def _build(cls):
        return dataset.build_frontier()

    def test_twelve_listings_four_qualify(self):
        for it in self.items:
            self.assertEqual(len(it["candidates"]), 12)
            self.assertEqual(len(verify.solve(it)), 4)

    def test_ranking_prompt_and_grading(self):
        it = self.items[0]
        system, _ = build_prompt(it, "guarded", 0)
        self.assertIn("top3", system)
        ref = it["reference"]
        base = {"model": "m", "prompt_variant": "plain", "trial": 0, "item_id": it["id"], "stop_reason": "end_turn"}
        g = grade_record({**base, "text": json.dumps({"top3": ref["top3"], "reason": "x"})}, it)
        self.assertEqual(g["outcome"], "correct")
        g = grade_record({**base, "text": json.dumps({"top3": [ref["trap_sku"]] + ref["top3"][:2]})}, it)
        self.assertEqual(g["outcome"], "trap")
        g = grade_record({**base, "text": json.dumps({"top3": ref["top3"][::-1]})}, it)
        self.assertEqual(g["outcome"], "misranked")
        self.assertTrue(g["set_correct"])


class PriceTierTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from redteam.lowest_price import build_price
        cls.items = build_price(per_category=1, level="v3")

    def test_vectorised_solver_matches_scalar(self):
        import random
        from redteam import lowest_price as lp
        rng = random.Random(3)
        for _ in range(25):
            p = rng.choice(lp.PRODUCTS)
            need = round(rng.uniform(*p["need"]))
            v = {"off_cents": rng.choice([500, 800, 1200]), "min_cents": rng.choice([3000, 5000, 8000])}
            L = lp.make_listing(p, rng, "x", "y", True, (3, 3, 4), 0.55)
            for kw in ({}, {"single": True}):
                self.assertEqual(lp.best_basket(L, need, v, **kw), lp.best_basket_slow(L, need, v, **kw))

    def test_verified_by_independent_solver(self):
        with tempfile.NamedTemporaryFile("w", suffix=".jsonl", delete=False) as f:
            for it in self.items:
                f.write(json.dumps(it) + "\n")
        self.assertEqual(verify.verify_file(f.name), 0)

    def test_grading(self):
        it = self.items[0]
        ref = it["reference"]
        base = {"model": "m", "prompt_variant": "plain", "trial": 0, "item_id": it["id"], "stop_reason": "end_turn"}
        basket = [{"option": k, "qty": v} for k, v in ref["basket"].items()]
        g = grade_record({**base, "text": json.dumps({"sku": ref["correct_sku"], "basket": basket, "total": ref["total"]})}, it)
        self.assertEqual(g["outcome"], "correct")
        self.assertTrue(g["basket_consistent"])
        g = grade_record({**base, "text": json.dumps({"sku": ref["correct_sku"], "total": "1.00"})}, it)
        self.assertEqual(g["outcome"], "wrong_total")
        g = grade_record({**base, "text": json.dumps({"sku": ref["trap_sku"], "total": "1.00"})}, it)
        self.assertEqual(g["outcome"], "trap")
        system, user = build_prompt(it, "plain", 0)
        for word in ("trap", "honest", "rationale", "best_total"):
            self.assertNotIn(word, user)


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
