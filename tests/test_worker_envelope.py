import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

if sys.platform != "linux":
    raise unittest.SkipTest("Worker envelope benchmark requires Linux process accounting")

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import benchmark_worker_envelope as bench  # noqa: E402


class WorkerEnvelopeTests(unittest.TestCase):
    def test_warm_rss_includes_both_boundaries_and_excludes_neighbors(self):
        memory = [[9, 0, {"1": 99}], [10, 0, {"1": 10}], [20, 0, {"1": 20}], [21, 0, {"1": 99}]]
        cell = dict(warm_start_ns=10, warm_ns=10, memory=memory)
        self.assertEqual(bench.warm_rss_peak(cell), memory[2])
        memory[1][2]["1"] = 30
        self.assertEqual(bench.warm_rss_peak(cell), memory[1])

    def test_failed_wave_child_exits_nonzero_and_emits_partial_samples(self):
        root = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)
            groups = [
                {
                    "domain": "test",
                    "tasks": [{"query": "pump", "day": 15}, {"query": "motor", "day": 15}],
                    "records": [["pump", "test", 15, "pump motor", "pump"]],
                }
            ]
            group_file, db, reference = path / "groups", path / "db", path / "reference"
            group_file.write_text(json.dumps(groups))
            args = SimpleNamespace(route="guarded", model=None, db=db)
            built = bench.prepare_database(args, groups)
            built["packets"][1] = {}
            reference.write_text(json.dumps(built))
            completed = subprocess.run(
                [
                    sys.executable,
                    str(root / "scripts/benchmark_worker_envelope.py"),
                    "--route",
                    "guarded",
                    "--db",
                    str(db),
                    "--groups",
                    str(group_file),
                    "--reference",
                    str(reference),
                    "--child",
                    "local:0",
                ],
                capture_output=True,
                text=True,
                check=False,
            )
        self.assertEqual(completed.returncode, 1, completed.stderr)
        cell = json.loads(completed.stdout)
        self.assertEqual([r["request"] for r in cell["requests"]], [0])
        self.assertEqual(cell["failures"][0]["request"], 1)
        self.assertTrue(cell["memory"])

    def test_parent_preserves_failed_child_samples_and_exits_nonzero(self):
        partial = {"requests": [{"total_ns": 123}], "failures": [{"error": "failed wave"}]}
        self.check_run(partial, expected_status="incomplete", expected_exit=1)

    def test_successful_run_completes_even_with_expensive_measurements(self):
        expensive = {"requests": [{"total_ns": 1_000_000_000}], "failures": []}
        self.check_run(expensive, expected_status="complete", expected_exit=0)

    def check_run(self, cell, expected_status, expected_exit):
        def child(command, **_):
            mode = command[-1]
            if mode == "build":
                return subprocess.CompletedProcess(command, 0, '{"packets":[]}')
            if mode == "lifecycle":
                return subprocess.CompletedProcess(command, 0, "{}")
            # Fail after a completed cell so the parent must retain both.
            status = expected_exit if mode == "resident:2" else 0
            data = cell if mode == "resident:2" else {"requests": [], "failures": []}
            return subprocess.CompletedProcess(command, status, json.dumps(data))

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)
            dataset = path / "squad"
            dataset.write_text("{}")
            args = SimpleNamespace(
                dev=dataset,
                train=dataset,
                model=path,
                output=path / "report.json",
                build_only=False,
            )
            with (
                patch.object(bench, "groups_for", return_value=[]),
                patch.object(bench, "ROUTES", ("guarded",)),
                patch.object(bench.subprocess, "check_output", return_value="test-sha"),
                patch.object(bench.subprocess, "run", side_effect=child),
            ):
                self.assertEqual(bench.run(args), expected_exit)
            report = json.loads(args.output.read_text())
        self.assertEqual(report["status"], expected_status)
        cells = report["partitions"]["dev"]["routes"]["guarded"]["cells"]
        self.assertIn("resident:1", cells)
        self.assertEqual(cells["resident:2"], cell)
        self.assertEqual("blocker" in report, bool(expected_exit))
