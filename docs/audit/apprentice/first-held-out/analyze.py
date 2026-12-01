"""Descriptive primary-capture analysis. Invoke only after the registered evaluator finishes."""

import argparse
import csv
import json
import shutil
import statistics
from collections import Counter, defaultdict
from pathlib import Path

ARMS = ("disabled", "record", "recall", "revision")
SCENARIOS = ("return", "moved-food")
STEPS = 256


def records(path):
    return [json.loads(line) for line in path.read_text().splitlines()]


def dump(path, obj):
    path.write_text(json.dumps(obj, indent=2, sort_keys=True) + "\n")


def table(path, rows):
    with path.open("w", newline="") as target:
        writer = csv.DictWriter(target, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def life(directory, seed, phases, scenario, arm, role, curves, phase_rows, examples):
    wire = records(directory / "wire.jsonl")
    decisions = wire[::2]
    outcomes = [line["felt"] for line in wire[1::2]]
    start = len(decisions) - STEPS
    if len(decisions) != len(phases) * STEPS:
        raise ValueError("Unexpected action count")
    notes = Counter(repeated_errors=0)
    seen_errors = set()
    meals = []
    pending_examples = []
    for pi, p in enumerate(phases):
        offset = pi * STEPS
        counts = curves[scenario, arm, p["name"]]
        total = 0
        for j in range(STEPS):
            i = offset + j
            if i < len(outcomes):
                total += outcomes[i]["event"] == "Ate"
            elif j == STEPS - 1 and i == len(decisions) - 1:
                # Registered gate already reconciled the independent final total.
                total = p["summary"]["meals"]
            counts[j] += total
        phase_rows.append(
            dict(
                scenario=scenario,
                arm=arm,
                seed=seed,
                phase=p["name"],
                first_meal=p["first_meal_step"],
                censored=p["right_censored"],
                latency_capped=p["first_meal_step"] or STEPS,
                **p["summary"],
            )
        )
    evaluation = phases[-1]
    delivered_meals = sum(f["event"] == "Ate" for f in outcomes[start:])
    final_meal_missing = evaluation["summary"]["meals"] - delivered_meals
    for i in range(start, len(decisions)):
        step = decisions[i]
        if (
            i < len(outcomes)
            and outcomes[i]["event"] == "Ate"
            or i == len(decisions) - 1
            and final_meal_missing
        ):
            meals.append(i)
        if i < len(outcomes) and outcomes[i]["event"] in ("Hurt", "Bumped", "AteNothing"):
            sense = step["sense"]
            signature = (
                sense["offset"]["x"],
                sense["offset"]["y"],
                step["act"],
                outcomes[i]["event"],
            )
            notes["repeated_errors"] += signature in seen_errors
            seen_errors.add(signature)
    memory_trace = records(directory / "trace.jsonl") if arm in ("recall", "revision") else []
    # Attribution trace entries for selections precede the corresponding evidence commit.
    selected_records = [r for r in memory_trace if "recalled" in r]
    selected = iter(selected_records)
    for i, step in enumerate(decisions):
        cites = step["citations"]
        selection = next((c["recalled"] for c in cites if "recalled" in c), None)
        decision = next(selected) if selection else None
        if selection and (
            decision["recalled"] != selection
            or decision["sense"] != step["sense"]
            or decision["action"] != step["act"]
        ):
            raise ValueError("Choice trace disagrees with wire")
        if i < start:
            continue
        notes["action_count"] += 1
        notes["vetoes"] += sum("veto" in c for c in cites)
        changed = False
        if selection:
            k = int(selection.split("-")[-1]) - 1
            source = decisions[k]
            changed = decision["fallback"] != step["act"]
            notes["selected"] += 1
            notes["changed"] += changed
            notes["source_training"] += k < start
            notes["source_b"] += (
                scenario == "return" and role == "experienced" and STEPS <= k < 2 * STEPS
            )
            target = source["sense"]["offset"]
            dx = target["x"] - step["sense"]["offset"]["x"]
            dy = target["y"] - step["sense"]["offset"]["y"]
            if abs(dx) <= 1 and abs(dy) <= 1:
                notes["target_visible"] += 1
                notes["visible_target_without_food"] += (
                    step["sense"]["view"][4 + dx + 3 * dy] != "Food"
                )
            if changed and not pending_examples and i < len(outcomes):
                pending_examples.append(
                    dict(
                        step_in_life=i + 1,
                        source_id=selection,
                        source={
                            "sense": source["sense"],
                            "action": source["act"],
                            "felt": outcomes[k],
                        },
                        decision=decision,
                        observed_outcome=outcomes[i],
                        meal_in_next_8_actions=any(i < j <= i + 8 for j in meals)
                        if i + 8 < len(decisions)
                        else None,
                    )
                )
        if i + 8 < len(decisions):
            group = "changed" if changed else "other"
            notes[group + "_windows"] += 1
            notes[group + "_windows_with_meal"] += any(i < j <= i + 8 for j in meals)
    if pending_examples and role == "experienced" and arm == "recall":
        examples[scenario, seed] = pending_examples[0]
    return notes


def analyze(primary, replay, gate, output):
    if gate["status"] != "complete" or gate["errors"] or gate["evaluation"] != "held_out":
        raise ValueError("Withhold scientific analysis: incomplete held-out evaluation")
    raw = output / "raw"
    raw.mkdir(exist_ok=True)
    phase_rows, decision_rows, examples = [], [], {}
    curves = defaultdict(lambda: [0] * STEPS)
    for scenario in SCENARIOS:
        for arm in ARMS:
            name = f"{scenario}-{arm}"
            for label, bundle in (("primary", primary), ("replay", replay)):
                shutil.copyfile(bundle / f"{name}.jsonl", raw / f"{label}-{name}.jsonl")
            report = records(primary / f"{name}.jsonl")
            launches = iter(records(primary / f"{name}.launches"))
            for row in report[1:-1]:
                phases = row["trial"]["phases"]
                for role, part in (("experienced", phases[:-1]), ("fresh", phases[-1:])):
                    directory = primary / "lives" / next(launches)["life"]
                    notes = life(
                        directory,
                        row["world_seed"],
                        part,
                        scenario,
                        arm,
                        role,
                        curves,
                        phase_rows,
                        examples,
                    )
                    decision_rows.append(
                        dict(scenario=scenario, arm=arm, seed=row["world_seed"], role=role, **notes)
                    )
    table(output / "phase-metrics.csv", phase_rows)
    keys = list(dict.fromkeys(k for r in decision_rows for k in r))
    table(output / "decision-metrics.csv", [{k: r.get(k, 0) for k in keys} for r in decision_rows])
    table(
        output / "meal-curves.csv",
        [
            dict(scenario=s, arm=a, phase=p, step=i + 1, mean_cumulative_meals=n / 200)
            for (s, a, p), curve in curves.items()
            for i, n in enumerate(curve)
        ],
    )
    cases = []
    for s in SCENARIOS:
        pairs = gate["contrasts"][s]["recall_vs_disabled"]["pairs"]
        for label, direction in (("positive", 1), ("negative", -1)):
            pair = next(
                (
                    r
                    for r in sorted(pairs, key=lambda r: r["seed"])
                    if r["log_difference"] * direction > 0
                ),
                None,
            )
            if pair:
                cases.append(
                    dict(
                        scenario=s,
                        direction=label,
                        pair=pair,
                        first_changed_decision=examples.get((s, pair["seed"])),
                    )
                )
    dump(output / "cases.json", cases)
    summaries = []
    for s in SCENARIOS:
        for a in ARMS:
            for role in ("experienced", "fresh"):
                phase = [
                    r for r in phase_rows if (r["scenario"], r["arm"], r["phase"]) == (s, a, role)
                ]
                decisions = [
                    r for r in decision_rows if (r["scenario"], r["arm"], r["role"]) == (s, a, role)
                ]
                totals = {k: sum(r.get(k, 0) for r in decisions) for k in keys[4:]}
                summaries.append(
                    dict(
                        scenario=s,
                        arm=a,
                        role=role,
                        n=len(phase),
                        mean_meals=statistics.mean(r["meals"] for r in phase),
                        restricted_mean_latency=statistics.mean(r["latency_capped"] for r in phase),
                        censored=sum(r["censored"] for r in phase),
                        mean_energy=statistics.mean(r["mean_energy"] for r in phase),
                        sleeps=sum(r["sleeps"] for r in phase),
                        hurts=sum(r["hurts"] for r in phase),
                        bumps=sum(r["bumps"] for r in phase),
                        **totals,
                    )
                )
    table(output / "summaries.csv", summaries)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("primary", "replay", "evaluator_json", "output"):
        parser.add_argument(arg, type=Path)
    args = parser.parse_args()
    analyze(args.primary, args.replay, json.loads(args.evaluator_json.read_text()), args.output)
