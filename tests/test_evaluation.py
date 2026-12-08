"""Regression guard for the existing labelled cases. Scoring lives outside the engine."""
import json
import unittest

from scripts.evaluate_phase2 import measure
from server.datasets import DATA, ROOT


class Evaluation(unittest.IsolatedAsyncioTestCase):
    async def test_emergency_and_routing_regression(self):
        for path in (DATA/"evaluation.jsonl",ROOT/"tests/assessment/blind.jsonl"):
            with self.subTest(split=path.name):
                rows=[json.loads(line) for line in path.read_text(encoding="utf8").splitlines()]
                score=await measure(rows,False)
                self.assertEqual(score["emergency_false_negatives"],[])
                self.assertEqual(score["classification_correct"],len(rows))
                self.assertEqual(score["correct_candidates"],score["route_candidates"])
                self.assertGreater(score["route_coverage"],.8)
                self.assertEqual(score["correct_pairs"],score["duplicate_pairs"])
                self.assertEqual(score["correct_pairs"],score["proposed_pairs"])
