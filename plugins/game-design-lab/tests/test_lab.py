import json
import math
import subprocess
import sys
import unittest
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1] / "skills" / "game-design-lab"
EXAMPLES = SKILL / "assets"
CLI = SKILL / "scripts" / "lab.py"


def load(name="digital"):
    return json.loads((EXAMPLES / f"{name}.json").read_text(encoding="utf-8"))


def invoke(*args, data=None, status=0):
    result = subprocess.run(
        [sys.executable, str(CLI), *args], capture_output=True, text=True,
        input=data if isinstance(data, str) else json.dumps(data), cwd=SKILL.parent,
    )
    if result.returncode != status or result.stderr:
        raise AssertionError(result)
    return json.loads(result.stdout)


class LabCase(unittest.TestCase):
    def blocked(self, plan, code):
        report = invoke("check", "-", data=plan, status=1)
        self.assertEqual(report["status"], "blocked")
        self.assertIn(code, [e["code"] for e in report["errors"]])
        self.assertNotIn("review", report)


class DesignTests(LabCase):
    def test_all_examples_pass_from_other_directory(self):
        for name in ("digital", "tabletop", "activity", "incentive"):
            with self.subTest(name=name):
                result = invoke("check", str(EXAMPLES / f"{name}.json"))
                self.assertEqual(result["status"], "ready_for_review")
                self.assertTrue(result["review"])
                self.assertTrue(result["sources"])

    def test_unknown_strategy(self):
        plan = load()
        plan["strategies"] = ["unverified"]
        self.blocked(plan, "strategy")

    def test_missing_blank_and_extra(self):
        plan = load()
        del plan["loop"]["action"]
        plan["loop"]["feedback"] = " "
        plan["playres"] = 1
        errors = invoke("check", "-", data=plan, status=1)["errors"]
        self.assertEqual({e["path"] for e in errors},
                         {"loop.action", "loop.feedback", "playres"})

    def test_false_is_not_zero(self):
        plan = load()
        plan["session"]["setup_s"] = False
        self.blocked(plan, "integer")

    def test_bad_shapes(self):
        for payload in (None, [], {"session": []}, {"strategies": [{}]}):
            with self.subTest(payload=payload):
                self.blocked(payload, "object" if not isinstance(payload, dict) else "required")

    def test_bad_json_and_duplicate_keys(self):
        for raw in ('{', '{"x":1,"x":2}', '{"bad":NaN}'):
            result = invoke("check", "-", data=raw, status=2)
            self.assertEqual(result["status"], "input_error")
            self.assertNotIn("review", result)

    def test_group_remainder(self):
        plan = load("activity")
        plan["players"] += 1
        self.blocked(plan, "groups")

    def test_missing_equipment(self):
        plan = load("tabletop")
        plan["kits"] = 1
        self.blocked(plan, "kits")

    def test_schedule_boundary(self):
        plan = load()
        plan["session"] = dict(setup_s=10, rounds=3, round_s=20, wrap_s=5, limit_s=75)
        plan.pop("scoring", None)
        self.assertEqual(invoke("check", "-", data=plan)["facts"]["total_s"], 75)
        plan["session"]["limit_s"] -= 1
        self.blocked(plan, "time")

    def test_reachability_gaps_and_forced_wins(self):
        plan = load()
        plan["session"]["rounds"] = 2
        score = plan["scoring"] = dict(deltas=[2, 4], target=5, rule="exact")
        self.blocked(plan, "unreachable")
        score["target"] = 6
        facts = invoke("check", "-", data=plan)["facts"]
        self.assertEqual(facts["reachable_totals"], 3)
        score.update(target=4, rule="at_least")
        self.blocked(plan, "forced_win")

    def test_budget_worst_case(self):
        plan = load("incentive")
        reward = plan["reward"]
        reward.update(unit_cost=3, per_person_cap=2, budget=6 * plan["players"])
        result = invoke("check", "-", data=plan)
        self.assertEqual(result["facts"]["max_cost"], reward["budget"])
        reward["budget"] -= 1
        self.blocked(plan, "budget")

    def test_incentive_requires_opt_out(self):
        plan = load("incentive")
        del plan["reward"]["opt_out"]
        self.blocked(plan, "required")
        del plan["reward"]
        self.blocked(plan, "required")

    def test_catalog(self):
        cards = invoke("list")["strategies"]
        self.assertGreaterEqual(len(cards), 6)
        for card in cards:
            for key in ("source", "basis", "apply", "type", "goal", "question"):
                self.assertTrue(card[key].strip())
            self.assertTrue(card["url"].startswith("https://"))
            self.assertTrue(card["limit"])
            self.assertTrue(card["test"])
        matches = invoke("list", "--goal", "激勵")["strategies"]
        self.assertIn("rewards", {c["id"] for c in matches})
        self.assertLess(len(matches), len(cards))

    def test_tide_study(self):
        study = json.loads(subprocess.check_output(
            [sys.executable, str(CLI.with_name("tide_study.py"))], text=True))
        self.assertEqual(study["decks"], math.factorial(8) // 2**4)
        self.assertEqual(study["paths_per_strategy"], 2520 * 256)
        self.assertEqual(study["random"]["counts"],
                         [2520 * math.comb(8, k) for k in range(9)])
        self.assertEqual(sum(study["memory"]["counts"]), 2520 * 256)
        self.assertEqual(study["memory"]["win_pct"]["4"], 100)
        self.assertAlmostEqual(study["memory"]["mean"], 17 / 3)

    def test_control_differs(self):
        plan = load()
        plan["trial"]["variant"] = plan["trial"]["control"]
        self.blocked(plan, "identical")


class TrialTests(LabCase):
    def setUp(self):
        self.plan = load()
        self.plan["trial"].update(min_per_arm=10, min_gain_pp=10, max_harm_pct=10)
        self.plan["observations"] = {
            "control": dict(n=10, success=5, harm=0),
            "variant": dict(n=10, success=6, harm=1),
        }

    def test_exact_threshold(self):
        report = invoke("check", "-", data=self.plan)
        self.assertEqual(report["pilot"]["decision"], "threshold_met")
        self.assertEqual(report["pilot"]["gain_pp"], 10)

    def test_small_or_failed_trial(self):
        for n, success, decision in [(9, 7, "insufficient"), (10, 5, "revise")]:
            self.plan["observations"]["variant"].update(n=n, success=success, harm=0)
            report = invoke("check", "-", data=self.plan)
            self.assertEqual(report["pilot"]["decision"], decision)

    def test_harm_overrides_small_sample(self):
        self.plan["observations"]["variant"].update(n=8, harm=1)
        self.blocked(self.plan, "guardrail")

    def test_counts_cannot_exceed_sample(self):
        self.plan["observations"]["control"]["success"] = 11
        self.blocked(self.plan, "count")
