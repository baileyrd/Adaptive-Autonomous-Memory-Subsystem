"""Evaluator-only attribution for an experienced life; never pass phase labels to the agent."""

import argparse
import json
from pathlib import Path


def inspect(lines, scenario):
    start = 512 if scenario == "return" else 256
    episodes = {}
    counts = {"selected": 0, "changed_action": 0, "from_training": 0, "from_b": 0, "vetoes": 0}
    seen_errors = set()
    counts["repeated_error_observations"] = 0
    first_veto = None
    example = None
    selection = None
    for line in lines:
        row = json.loads(line)
        if "evidence" in row and "felt" in row:
            if len(episodes) >= start and row["felt"]["event"] in {"Bumped", "Hurt", "AteNothing"}:
                signature = (
                    json.dumps(row["sense"]["offset"], sort_keys=True),
                    row["action"],
                    row["felt"]["event"],
                )
                counts["repeated_error_observations"] += signature in seen_errors
                seen_errors.add(signature)
            episodes[row["evidence"]] = row
            if selection and example is None:
                example = {
                    "source": episodes[selection["recalled"]],
                    "choice": selection,
                    "observed": row,
                }
            selection = None
        elif len(episodes) >= start and "recalled" in row:
            source = int(row["recalled"].removeprefix("ev-step-"))
            if row["recalled"] not in episodes:
                raise ValueError("selection without prior evidence")
            counts["selected"] += 1
            counts["from_training"] += source <= start
            counts["from_b"] += scenario == "return" and 256 < source <= 512
            if row["fallback"] != row["action"]:
                counts["changed_action"] += 1
                selection = row
        elif len(episodes) >= start and "veto" in row:
            counts["vetoes"] += 1
            if first_veto is None:
                first_veto = {
                    "meal": episodes[row["veto"]],
                    "correction": [episodes[eid] for eid in row["support"]],
                }
    return {
        "evaluation_felt_records": len(episodes) - start,
        "counts": counts,
        "first_veto": first_veto,
        "first_changed_example": example,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scenario", choices=("return", "moved-food"))
    parser.add_argument("experienced_trace", type=Path)
    args = parser.parse_args()
    with args.experienced_trace.open(encoding="utf-8") as stream:
        print(json.dumps(inspect(stream, args.scenario), indent=2, sort_keys=True))
