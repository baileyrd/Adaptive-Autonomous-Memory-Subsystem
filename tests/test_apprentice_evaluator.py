"""Small fabricated reports exercise held-out logic without running evaluation worlds."""

import hashlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import evaluate_apprentice as evaluator
from apprentice_agent import Life, serve
from capture_apprentice import AGENT, ARMS, SCENARIOS


def write_rows(path, data):
    path.write_text("".join(json.dumps(item) + "\n" for item in data))


class EvaluatorTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        self.harness = root / "fixture"
        self.harness.write_bytes(b"synthetic")
        self.bundles = [root / "one", root / "two"]
        self.enterContext(patch.object(evaluator, "STEPS", 2))
        self.enterContext(patch.dict(evaluator.SEEDS, {"held-out": range(31, 33)}))
        for bundle in self.bundles:
            (bundle / "lives").mkdir(parents=True)
            (bundle / "manifest.json").write_text(
                json.dumps(
                    {
                        "split": "held-out",
                        "agent_sha256": hashlib.sha256(AGENT.read_bytes()).hexdigest(),
                        "harness_sha256": hashlib.sha256(b"synthetic").hexdigest(),
                        "command": ["python", "agent"],
                    }
                )
            )
            for scenario, names in SCENARIOS.items():
                for arm in ARMS:
                    self.fixture(bundle, scenario, names, arm)

    def fixture(self, bundle, scenario, names, arm):
        stem = bundle / f"{scenario}-{arm}"
        records = [
            {
                "type": "plan",
                "schema": 2,
                "protocol": 1,
                "evaluation": "held_out",
                "scenario": scenario.replace("-", "_"),
                "split": "held-out",
                "seed_start": 31,
                "seed_end_exclusive": 33,
                "agent_seed": 17,
                "steps_per_phase": 2,
                "minimum_gain": 0.1,
                "metric": "paired_meal_change",
                "command": ["python", "agent", arm, "--stores", "lives", "--trace"],
            }
        ]
        launches = []
        for seed in (31, 32):
            summary = {
                "steps": 2,
                "sleeps": 0,
                "meals": 0,
                "hurts": 0,
                "bumps": 0,
                "mean_energy": 48,
                "mean_time_to_food": None,
            }
            phases = [
                {"name": n, "summary": summary, "first_meal_step": None, "right_censored": True}
                for n in names
            ]
            records.append(
                {
                    "type": "trial",
                    "world_seed": seed,
                    "trial": {
                        "phases": phases,
                        "error": None,
                        "food_moved": 1 if scenario == "moved-food" else None,
                    },
                }
            )
            for role, part in enumerate([phases[:-1], phases[-1:]]):
                name = f"life-{scenario}-{arm}-{seed}-{role}-{bundle.name}"
                path = bundle / "lives" / name
                path.mkdir()
                launches.append({"arm": arm, "life": name, "agent_seed": 17})
                sense = {"sense": {"energy": 48, "view": ["Wall"] * 9, "offset": {"x": 0, "y": 0}}}
                felt = {"felt": {"event": "Rested", "energy": 48, "slept": False}}
                messages = [json.dumps(x) + "\n" for x in [sense, felt] * 2 * len(part)]
                with (path / "wire.jsonl").open("w") as observer:
                    serve(Life(arm, path, 17, None), messages, io.StringIO(), observer)
        records.append(
            {
                "type": "result",
                "result": {
                    "evaluation": "held_out",
                    "status": "complete",
                    "estimate": 0,
                    "mean_meal_difference": 0,
                    "interval90": [0, 0],
                    "verdict": "missed",
                },
            }
        )
        write_rows(stem.with_suffix(".jsonl"), records)
        write_rows(stem.with_suffix(".launches"), launches)

    def evaluate(self):
        return evaluator.evaluate(*self.bundles, "held-out", self.harness)

    def test_equivalent_controls_and_missing_terminal_delivery(self):
        path = next((self.bundles[0] / "lives").glob("life-return-disabled-*/wire.jsonl"))
        wire = evaluator.rows(path)
        write_rows(path, wire[:-1])
        result = self.evaluate()
        self.assertEqual(result["errors"], [])
        self.assertEqual(result["last_outcomes_reconstructed"], 1)
        self.assertEqual(result["verdict"], "missed")
        write_rows(path, wire[:-2])
        self.assertIsNone(self.evaluate()["verdict"])

    def test_changed_control_observation_preserves_aggregate_but_fails_gate(self):
        for bundle in self.bundles:
            path = bundle / f"lives/life-return-disabled-31-0-{bundle.name}/wire.jsonl"
            wire = evaluator.rows(path)
            wire[0]["sense"]["offset"]["y"] = 7
            write_rows(path, wire)
        result = self.evaluate()
        self.assertIsNone(result["verdict"])
        self.assertIn("trajectory mismatch", str(result["errors"]))

    def test_seed_pair_classification_and_partial_failure(self):
        path = self.bundles[0] / "return-record.jsonl"
        orig = evaluator.rows(path)
        for idx, changes in [
            (1, {"world_seed": 32}),
            (0, {"evaluation": "diagnostic"}),
            (-1, {"result": {"status": "incomplete"}}),
        ]:
            mutated = [*orig]
            mutated[idx] = {**mutated[idx], **changes}
            write_rows(path, mutated)
            result = self.evaluate()
            self.assertEqual(result["status"], "incomplete")
            self.assertIsNone(result["verdict"])

    def test_future_or_missing_citation_withholds_verdict(self):
        path = self.bundles[0] / "lives/life-return-recall-31-0-one/wire.jsonl"
        wire = evaluator.rows(path)
        wire[0]["sense"]["view"] = ["Empty"] * 9
        wire[0]["citations"] = [{"recalled": "ev-step-000002"}]
        write_rows(path, wire)
        result = self.evaluate()
        self.assertIsNone(result["verdict"])
        self.assertIn("citation", str(result["errors"]))

    def test_known_nonzero_contrast(self):
        base = {31: ([], [1, 1]), 32: ([], [3, 1])}
        test = {31: ([], [3, 1]), 32: ([], [7, 1])}
        result = evaluator.contrast(test, base)
        self.assertAlmostEqual(result["estimate"], 1)
        self.assertEqual(evaluator.verdict(*result["interval90"]), "met")
