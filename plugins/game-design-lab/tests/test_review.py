import copy
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from test_lab import CLI, EXAMPLES, invoke


class ReviewTests(unittest.TestCase):
    def setUp(self):
        self.base = json.loads((EXAMPLES / "review.json").read_text(encoding="utf-8"))
        self.after = copy.deepcopy(self.base)
        self.after["version"] = "v2"

    def compare(self, status=0):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "候選 版本.json"
            path.write_text(json.dumps(self.after), encoding="utf-8")
            return invoke("review", "-", "--candidate", str(path), data=self.base, status=status)

    def test_separate_mechanic_cards(self):
        all_cards = invoke("mechanics")["cards"]
        self.assertEqual([c["page"] for c in all_cards], list(range(1, 21)))
        self.assertEqual(len({c["id"] for c in all_cards}), 20)
        self.assertEqual(invoke("mechanics", "--goal", "快速重試")["cards"][0]["page"], 14)

    def test_existing_game_needs_no_new_design(self):
        report = invoke("review", "-", data=self.base)
        self.assertEqual(report["status"], "ready_for_review")
        self.assertEqual(report["findings"][0]["id"], "retry_ms")
        self.assertEqual(report["findings"][0]["source"], self.base["checks"][0]["source"])
        self.assertTrue(report["review"])

    def test_unknown_is_not_zero(self):
        self.base["checks"][0]["value"] = None
        report = invoke("review", "-", data=self.base)
        self.assertEqual(report["unverified"], ["retry_ms"])
        self.assertFalse(report["findings"])

    def test_reject_invalid_measurements(self):
        for value in (False, "200", [], 2.5):
            self.base["checks"][0]["value"] = value
            report = invoke("review", "-", data=self.base, status=1)
            self.assertNotIn("review", report)

    def test_unknown_card_and_duplicate_check(self):
        self.base["mechanics"] = ["no-such-card"]
        self.base["checks"] *= 2
        report = invoke("review", "-", data=self.base, status=1)
        self.assertEqual({e["code"] for e in report["errors"]}, {"mechanic", "duplicate"})

    def test_blocker_blocks_and_can_be_fixed(self):
        self.base["checks"][1]["value"] = 1
        report = invoke("review", "-", data=self.base, status=1)
        self.assertNotIn("review", report)
        self.assertEqual(report["findings"][0]["priority"], "blocker")
        self.assertIn("state_leaks", self.compare()["comparison"]["resolved"])

    def test_unknown_blocker_blocks(self):
        self.base["checks"][1]["value"] = None
        report = invoke("review", "-", data=self.base, status=1)
        self.assertNotIn("review", report)

    def test_no_evidence(self):
        self.base["checks"] = [dict(self.base["checks"][0], value=None)]
        report = invoke("review", "-", data=self.base, status=1)
        self.assertIn("no_evidence", {e["code"] for e in report["errors"]})
        self.assertNotIn("review", report)

    def test_minimum_guardrail(self):
        for snap in (self.base, self.after):
            snap["checks"][1].update(rule="min", priority="guardrail", value=2, target=2)
        self.after["checks"][1]["value"] = 1
        result = self.compare(1)
        self.assertEqual(result["errors"][0]["code"], "guardrail")
        self.assertNotIn("review", result)

    def test_reordered_metrics_and_exact_threshold(self):
        self.after["checks"][0]["value"] = self.base["checks"][0]["target"]
        self.after["checks"].reverse()
        diff = self.compare()["comparison"]
        self.assertEqual(diff["resolved"], ["retry_ms"])
        self.assertEqual(diff["delta"]["retry_ms"], -800)

    def test_regression_overrides_gain(self):
        self.after["checks"][0]["value"] = 10
        self.after["checks"][1]["value"] = 1
        report = self.compare(1)
        self.assertIn("state_leaks", report["comparison"]["regressed"])
        self.assertNotIn("review", report)

    def test_lost_measurement_is_not_improvement(self):
        self.after["checks"][0]["value"] = None
        self.assertEqual(self.compare(1)["comparison"]["lost"], ["retry_ms"])

    def test_same_result_detected(self):
        self.assertEqual(self.compare()["comparison"]["changed"], [])

    def test_different_conditions_or_relaxed_goal(self):
        for key in ("scenario", "target", "missing", "version"):
            with self.subTest(key=key):
                self.after = copy.deepcopy(self.base)
                if key != "version":
                    self.after["version"] = "v2"
                if key == "scenario":
                    self.after["scenario"] = "另一張地圖"
                elif key == "target":
                    self.after["checks"][0]["target"] += 1000
                elif key == "missing":
                    self.after["checks"].pop()
                result = self.compare(1)
                self.assertNotIn("review", result)
                self.assertIn("incomparable", {e["code"] for e in result["errors"]})

    def test_tide_comparison(self):
        result = json.loads(subprocess.check_output(
            [sys.executable, str(CLI.with_name("tide_review.py"))], text=True))
        self.assertEqual(result["decks"], 2520)
        self.assertEqual(result["baseline"]["choices"], [4320, 3840, 3120, 2160])
        self.assertEqual(result["candidate"]["choices"], [4320, 2520, 3120, 3480])
        self.assertEqual(result["report"]["comparison"]["delta"]["seat_gap"], -360)
        self.assertEqual(result["report"]["comparison"]["delta"]["min_informed"], 0)
