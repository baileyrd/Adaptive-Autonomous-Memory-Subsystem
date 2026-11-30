"""Collect harness stdout and serial adapter launch receipts into a new evaluator bundle."""

import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path

from apprentice_agent import ARMS

SCENARIOS = {
    "return": ["first_a", "b", "experienced", "fresh"],
    "moved-food": ["warmup", "experienced", "fresh"],
}
SEEDS = {"smoke": range(101, 103), "tune": range(201, 211), "held-out": range(10001, 10201)}
AGENT = Path(__file__).with_name("apprentice_agent.py").resolve()


def capture(harness, split, bundle):
    bundle.mkdir(mode=0o700)
    (bundle / "lives").mkdir(mode=0o700)
    command = [sys.executable, str(AGENT)]
    manifest = {
        "split": split,
        "harness_sha256": hashlib.sha256(harness.read_bytes()).hexdigest(),
        "agent_sha256": hashlib.sha256(AGENT.read_bytes()).hexdigest(),
        "command": command,
    }
    (bundle / "manifest.json").write_text(json.dumps(manifest))
    for scenario in SCENARIOS:
        for arm in ARMS:
            stem = bundle / f"{scenario}-{arm}"
            with (
                stem.with_suffix(".jsonl").open("xb") as report,
                stem.with_suffix(".launches").open("xb") as launches,
            ):
                subprocess.run(
                    [
                        str(harness.resolve()),
                        scenario,
                        split,
                        "--",
                        *command,
                        arm,
                        "--stores",
                        "lives",
                        "--trace",
                    ],
                    cwd=bundle,
                    stdout=report,
                    stderr=launches,
                    check=True,
                )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("harness", type=Path)
    parser.add_argument("split", choices=SEEDS)
    parser.add_argument("new_bundle", type=Path)
    args = parser.parse_args()
    capture(args.harness, args.split, args.new_bundle)
