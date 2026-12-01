"""Cross-check terminal felt against pinned simulator physics on archived observations."""

import argparse
import json
from collections import Counter
from pathlib import Path


def load(path):
    return [json.loads(line) for line in path.read_text().splitlines()]


def from_sense(choice):
    sense, action = choice["sense"], choice["act"]
    index = {"North": 1, "East": 5, "South": 7, "West": 3, "Eat": 4, "Rest": 4}[action]
    cell = sense["view"][index]
    if action == "Eat":
        event = "Ate" if cell == "Food" else "AteNothing"
    elif action == "Rest":
        event = "Rested"
    else:
        event = {"Wall": "Bumped", "Hazard": "Hurt"}.get(cell, "Moved")
    # Physiology::default and Sim::step at the registered harness commit.
    remaining = max(
        0,
        min(
            100,
            sense["energy"]
            - 1
            - (action not in ("Eat", "Rest"))
            - 10 * (event == "Hurt")
            + 25 * (event == "Ate"),
        ),
    )
    return {"energy": remaining or 50, "event": event, "slept": remaining == 0}


def verify(bundle, seen_stores):
    counts = Counter()
    for launch_file in sorted(bundle.glob("*.launches")):
        launches = iter(load(launch_file))
        for row in load(launch_file.with_suffix(".jsonl"))[1:-1]:
            phases = row["trial"]["phases"]
            for group in (phases[:-1], phases[-1:]):
                directory = bundle / "lives" / next(launches)["life"]
                db = directory / "memory.db"
                stat = db.stat()
                ident = (stat.st_dev, stat.st_ino)
                if (
                    db.is_symlink()
                    or directory.resolve().parent != (bundle / "lives").resolve()
                    or ident in seen_stores
                ):
                    raise ValueError(f"Aliased original store: {directory.name}")
                seen_stores.add(ident)
                counts["distinct_original_stores"] += 1
                wire = load(directory / "wire.jsonl")
                predicted = [from_sense(c) for c in wire[::2]]
                if len(predicted) != len(group) * 256:
                    raise ValueError(f"Action count mismatch: {directory.name}")
                for observed, expected in zip(wire[1::2], predicted):
                    if observed["felt"] != expected:
                        raise ValueError(
                            f"Delivered outcome disagrees with physics: {directory.name}"
                        )
                    counts["delivered_checks"] += 1
                for idx, phase in enumerate(group):
                    steps = predicted[idx * 256 : (idx + 1) * 256]
                    summary = phase["summary"]
                    checks = {
                        "meals": sum(s["event"] == "Ate" for s in steps),
                        "hurts": sum(s["event"] == "Hurt" for s in steps),
                        "bumps": sum(s["event"] == "Bumped" for s in steps),
                        "mean_energy": sum(s["energy"] for s in steps) / 256,
                        "sleeps": sum(s["slept"] for s in steps),
                    }
                    if any(summary[k] != v for k, v in checks.items()):
                        raise ValueError(f"Independent phase total mismatch: {directory.name}")
                    counts["recounted_phases"] += 1
                counts["terminal_absent" if len(wire) % 2 else "terminal_delivered"] += 1
    return counts


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("primary", type=Path)
    parser.add_argument("replay", type=Path)
    args = parser.parse_args()
    seen_stores = set()
    print(
        json.dumps(
            {label: verify(getattr(args, label), seen_stores) for label in ("primary", "replay")},
            indent=2,
            sort_keys=True,
        )
    )
