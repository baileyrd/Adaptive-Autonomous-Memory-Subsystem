import gzip
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from aams.storage import AccessContext, SQLiteMemoryStore

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts/apprentice_agent.py"
READ = AccessContext("controller", "life")


def sense(x=0, food=False):
    view = ["Empty"] * 9
    view[4] = "Food" if food else "Empty"
    return {"sense": {"view": view, "offset": {"x": x, "y": 0}, "energy": 48}}


def felt(event, slept=False):
    return {"felt": {"event": event, "energy": 47, "slept": slept}}


def wire(messages):
    return "".join(json.dumps(msg) + "\n" for msg in messages)


class AdapterTest(unittest.TestCase):
    def setUp(self):
        parent = tempfile.TemporaryDirectory()
        self.addCleanup(parent.cleanup)
        self.parent = Path(parent.name)

    def command(self, arm):
        return [sys.executable, str(SCRIPT), arm, "--stores", str(self.parent), "--trace", "17"]

    def launch(self, arm, events):
        before = set(self.parent.iterdir())
        result = subprocess.run(
            self.command(arm), input=wire(events), text=True, capture_output=True, timeout=20
        )
        paths = set(self.parent.iterdir()) - before
        self.assertEqual(len(paths), 1)
        self.assertEqual(result.returncode, 0, result.stderr)
        directory = paths.pop()
        trace = [json.loads(line) for line in (directory / "trace.jsonl").read_text().splitlines()]
        return directory, result.stdout, trace

    def test_sentinel_survives_sleep_and_is_absent_from_fresh_and_replay(self):
        # Store a distinctive meal using only the normal wire. A later choice
        # cites that exact evidence after an intervening sleep outcome.
        first = [sense(9, True), felt("Ate"), sense(), felt("Rested", True), sense(), felt("Moved")]
        life, actions, trace = self.launch("recall", first)
        sentinel = "ev-step-000001"
        self.assertEqual(trace[-2]["recalled"], sentinel)
        self.assertEqual(json.loads(actions.splitlines()[-1]), {"act": "East"})
        evidence = SQLiteMemoryStore(life / "memory.db").get_evidence(READ, sentinel)
        self.assertEqual(json.loads(evidence.payload)["sense"]["offset"]["x"], 9)
        for arm in ("disabled", "recall"):
            with self.subTest(arm=arm):
                # Inspect a live new process after its first sense but before
                # its first outcome could have written a local evidence row.
                before = set(self.parent.iterdir())
                with subprocess.Popen(
                    self.command(arm), stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True
                ) as process:
                    try:
                        process.stdin.write(wire([sense()]))
                        process.stdin.flush()
                        self.assertIn("act", json.loads(process.stdout.readline()))
                        (directory,) = set(self.parent.iterdir()) - before
                        self.assertIsNone(
                            SQLiteMemoryStore(directory / "memory.db").get_evidence(READ, sentinel)
                        )
                        self.assertEqual((directory / "trace.jsonl").read_text(), "")
                        process.stdin.write(wire([felt("Moved")]))
                        process.stdin.close()
                        self.assertEqual(process.wait(timeout=10), 0)
                    finally:
                        process.kill()
        self.assertEqual(self.launch("recall", first)[1:], (actions, trace))

    def test_write_placebo_and_revision_arms(self):
        events = [sense(9, True), felt("Ate"), sense(9), felt("Moved"), sense(), felt("Moved")]
        disabled, base, _ = self.launch("disabled", events)
        self.assertIsNone(
            SQLiteMemoryStore(disabled / "memory.db").get_evidence(READ, "ev-step-000001")
        )
        recorded, placebo, trace = self.launch("record", events)
        self.assertEqual(base, placebo)
        self.assertIsNotNone(
            SQLiteMemoryStore(recorded / "memory.db").get_evidence(READ, "ev-step-000001")
        )
        self.assertFalse(any("recalled" in row for row in trace))
        revised, _, trace = self.launch("revision", events)
        history = SQLiteMemoryStore(revised / "memory.db").belief_history(READ, "food-9-0")
        self.assertEqual(len(history), 2)
        self.assertEqual(history[-1].proposal.refute_ids, ("ev-step-000001",))
        self.assertTrue(any("veto" in row for row in trace))

    def test_disabled_counterfactual_on_identical_experienced_histories(self):
        for path in sorted((ROOT / "docs/audit/apprentice").glob("*-life101.jsonl.gz")):
            with self.subTest(path=path.name), gzip.open(path, "rt") as stream:
                events, expected, changed = [], [], 0
                fallback = None
                for line in stream:
                    row = json.loads(line)
                    if "recalled" in row:
                        fallback = row["fallback"]
                    if "felt" in row:
                        events.extend([{"sense": row["sense"]}, {"felt": row["felt"]}])
                        expected.append(fallback or row["action"])
                        changed += expected[-1] != row["action"]
                        fallback = None
                _, actions, _ = self.launch("disabled", events)
                self.assertEqual(
                    [json.loads(line)["act"] for line in actions.splitlines()], expected
                )
                if path.name.startswith("recall-"):
                    self.assertGreater(changed, 0)

    def test_rejects_malformed_or_out_of_order_events(self):
        for events in [
            [felt("Ate")],
            [sense(), sense()],
            [{"world_seed": 7}],
            [{"sense": {}}],
            [sense()],
        ]:
            result = subprocess.run(
                self.command("recall"),
                input=wire(events),
                capture_output=True,
                text=True,
                timeout=20,
            )
            self.assertNotEqual(result.returncode, 0)
            self.assertTrue(result.stderr)
            self.assertTrue(
                all(set(json.loads(line)) == {"act"} for line in result.stdout.splitlines())
            )

    @unittest.skipUnless(
        os.environ.get("APPRENTICE_BEHAVIOR"), "set APPRENTICE_BEHAVIOR to the pinned executable"
    )
    def test_harness_schema_and_replay(self):
        for scenario in ("return", "moved-food"):
            cmd = [
                os.environ["APPRENTICE_BEHAVIOR"],
                scenario,
                "smoke",
                "--",
                *self.command("recall")[:-1],
            ]

            # V1 strips the Python path from the environment. Use an interpreter
            # with the editable AAMS package installed, as in the real run.
            def execute():
                lines = subprocess.check_output(cmd, text=True, timeout=240).splitlines()
                plan, first, second, aggregate = map(json.loads, lines)
                self.assertEqual(
                    (plan["protocol"], plan["schema"], plan["evaluation"]), (1, 2, "diagnostic")
                )
                self.assertEqual([first["world_seed"], second["world_seed"]], [101, 102])
                self.assertEqual(aggregate["result"]["status"], "complete")
                self.assertIsNone(aggregate["result"]["verdict"])
                return lines

            self.assertEqual(execute(), execute())
