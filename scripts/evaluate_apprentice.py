"""Verify independent archived captures of the registered Apprentice experiment."""

import argparse
import hashlib
import json
import math
import statistics
from pathlib import Path

from aams.contracts import MemoryKind
from aams.storage import AccessContext, SQLiteMemoryStore
from apprentice_agent import ARMS, check_felt, check_sense, fallback_move, key
from capture_apprentice import AGENT, SCENARIOS, SEEDS

ACCESS = AccessContext("controller", "life")
STEPS = 256


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def rows(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def digest(value):
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


def interval(logs):
    mean = statistics.mean(logs)
    half = 1.645 * statistics.stdev(logs) / math.sqrt(len(logs))
    return [math.expm1(mean - half), math.expm1(mean), math.expm1(mean + half)]


def verdict(lo, hi):
    return "met" if lo >= 0.10 else "missed" if hi < 0.10 else "unclear"


def summary(outcomes):
    meals = [i for i, f in enumerate(outcomes, 1) if f["event"] == "Ate"]
    events = [f["event"] for f in outcomes]
    return {
        "steps": len(events),
        "meals": len(meals),
        "bumps": events.count("Bumped"),
        "hurts": events.count("Hurt"),
        "sleeps": sum(f["slept"] for f in outcomes),
        "mean_energy": statistics.mean(f["energy"] for f in outcomes),
    }, next(iter(meals), None)


def final_felt(prefix, action, final_summary):
    # The pinned Sim has three movement events, two eat events and one rest event.
    # Subtract the 255 witnessed outcomes from the evaluator's exact 256-step totals.
    totals, _ = summary(prefix)
    special = {"meals": "Ate", "hurts": "Hurt", "bumps": "Bumped"}
    deltas = {k: final_summary[k] - totals[k] for k in special}
    require(
        all(n in (0, 1) for n in deltas.values()) and sum(deltas.values()) <= 1,
        "invalid last-event residual",
    )
    default = {"Eat": "AteNothing", "Rest": "Rested"}.get(action, "Moved")
    event = next((special[k] for k, n in deltas.items() if n), default)
    slept = final_summary["sleeps"] - totals["sleeps"]
    energy = final_summary["mean_energy"] * STEPS - sum(f["energy"] for f in prefix)
    require(
        slept in (0, 1) and float(energy).is_integer() and 0 <= energy <= 100,
        "invalid last body state",
    )
    return {"event": event, "energy": int(energy), "slept": bool(slept)}


def check_citations(notes, prior, canonical, arm, sense, action):
    fallback, moves = fallback_move(17, sense)
    chosen = None
    require(len(notes) <= 4, "too many memory citations")
    for note in notes:
        require(
            arm in ("recall", "revision") and moves and sense["energy"] % 4 == 0 and chosen is None,
            "unexpected memory use",
        )
        veto = set(note) == {"veto", "support"} and arm == "revision"
        require(veto or set(note) == {"recalled"}, "invalid citation type")
        eid = note["veto" if veto else "recalled"]
        require(
            eid in prior
            and canonical.get(eid) == prior[eid]
            and prior[eid]["felt"]["event"] == "Ate",
            "missing, future, unauthorized or unrelated meal citation",
        )
        target = prior[eid]["sense"]["offset"]
        if veto:
            require(len(note["support"]) == 1, "invalid veto evidence")
            support = note["support"][0]
            require(
                support in prior and canonical.get(support) == prior[support],
                "invalid veto support",
            )
            observation = prior[support]["sense"]
            require(
                key(observation["offset"]) == key(target) and observation["view"][4] != "Food",
                "unrelated veto support",
            )
        else:
            dx, dy = target["x"] - sense["offset"]["x"], target["y"] - sense["offset"]["y"]
            chosen = next(
                (direction for direction, _, mx, my in moves if dx * mx + dy * my > 0), None
            )
            require(chosen is not None, "unusable citation")
    require(action == (chosen or fallback), "action inconsistent with cited evidence or fallback")


def audit_life(directory, arm, phases):
    db = directory / "memory.db"
    require(db.is_file(), "missing canonical store")
    store = SQLiteMemoryStore(db)
    canonical = {}
    for formation, evidence in store.scan_recall(
        ACCESS, recorded_as_of=None, effective_at=None, kinds=(MemoryKind.EXPERIENCE,)
    ):
        for eid, record in evidence.items():
            require(
                record.scope == formation.scope == ACCESS.scope
                and record.source_actor == "apprentice-wire"
                and record.producer == ACCESS.principal
                and record.source_locator == formation.formation_id
                and eid == "ev-" + formation.formation_id,
                "invalid canonical source",
            )
            canonical[eid] = json.loads(record.payload)
    wire = rows(directory / "wire.jsonl")
    length = len(phases) * STEPS
    require(len(wire) in (2 * length, 2 * length - 1), "incomplete life trajectory")
    reconstructed = len(wire) % 2
    prior, trajectory, sources = {}, [], []
    for phase_idx, phase in enumerate(phases):
        outcomes = []
        for n in range(phase_idx * STEPS, (phase_idx + 1) * STEPS):
            decision = wire[2 * n]
            require(set(decision) == {"sense", "act", "citations"}, "missing decision receipt")
            sense, action, notes = decision["sense"], decision["act"], decision["citations"]
            check_sense(sense)
            require(isinstance(notes, list), "invalid citation list")
            check_citations(notes, prior, canonical, arm, sense, action)
            if 2 * n + 1 == len(wire):
                felt = final_felt(outcomes, action, phase["summary"])
            else:
                message = wire[2 * n + 1]
                require(set(message) == {"felt"}, "missing outcome")
                felt = message["felt"]
            check_felt(felt)
            allowed = {"Eat": {"Ate", "AteNothing"}, "Rest": {"Rested"}}.get(
                action, {"Moved", "Hurt", "Bumped"}
            )
            require(felt["event"] in allowed, "impossible action outcome")
            outcomes.append(felt)
            episode = {"sense": sense, "act": action, "felt": felt}
            prior[f"ev-step-{n + 1:06}"] = episode
            trajectory.append(episode)
            sources.append(notes)
        elapsed = hunt = 0
        for outcome in outcomes:
            elapsed += 1
            if outcome["event"] == "Ate":
                hunt += elapsed
                elapsed = 0
            if outcome["slept"]:
                elapsed = 0
        totals, first = summary(outcomes)
        expected_hunt = hunt / totals["meals"] if totals["meals"] else None
        observed_hunt = phase["summary"]["mean_time_to_food"]
        require(
            observed_hunt is None
            if expected_hunt is None
            else math.isclose(observed_hunt, expected_hunt),
            "hunt time mismatch",
        )
        require(
            all(phase["summary"][k] == v for k, v in totals.items())
            and phase["first_meal_step"] == first
            and phase["right_censored"] is (first is None),
            "phase summary disagrees with trajectory",
        )
    if arm == "disabled":
        require(not canonical, "disabled arm stored experiences")
    else:
        required_ids = set(prior) - {f"ev-step-{length:06}"}
        require(
            required_ids <= canonical.keys() <= prior.keys()
            and all(prior[k] == v for k, v in canonical.items()),
            "canonical history differs from observed life",
        )
    return digest(trajectory), digest(sources), reconstructed


def audit_arm(bundle, scenario, arm, split, command, used):
    stem = bundle / f"{scenario}-{arm}"
    report = rows(stem.with_suffix(".jsonl"))
    launches = rows(stem.with_suffix(".launches"))
    seeds = SEEDS[split]
    kind = "held_out" if split == "held-out" else "diagnostic"
    plan = report[0]
    expected = {
        "type": "plan",
        "protocol": 1,
        "schema": 2,
        "scenario": scenario.replace("-", "_"),
        "split": split,
        "evaluation": kind,
        "agent_seed": 17,
        "steps_per_phase": STEPS,
        "seed_start": seeds.start,
        "seed_end_exclusive": seeds.stop,
        "metric": "paired_meal_change",
        "minimum_gain": 0.1,
        "command": [*command, arm, "--stores", "lives", "--trace"],
    }
    require(all(plan.get(k) == v for k, v in expected.items()), "plan mismatch")
    require(
        len(report) == len(seeds) + 2 and len(launches) == 2 * len(seeds),
        "wrong trial or launch count",
    )
    data = {}
    residuals = 0
    for i, seed in enumerate(seeds):
        row = report[1 + i]
        require(
            row["type"] == "trial" and row["world_seed"] == seed and row["trial"]["error"] is None,
            "failed, missing, duplicate or reordered seed",
        )
        moved = row["trial"]["food_moved"]
        require(
            moved is None if scenario == "return" else type(moved) is int and moved > 0,
            "relocation mismatch",
        )
        phases = row["trial"]["phases"]
        require([p["name"] for p in phases] == SCENARIOS[scenario], "missing or reordered phases")
        traces = []
        for launch, group in zip(
            launches[2 * i : 2 * i + 2], (phases[:-1], phases[-1:]), strict=True
        ):
            name = launch["life"]
            require(
                isinstance(name, str)
                and name.startswith("life-")
                and Path(name).name == name
                and launch["arm"] == arm
                and launch["agent_seed"] == 17,
                "invalid launch receipt",
            )
            lives = bundle / "lives"
            directory = lives / name
            db = directory / "memory.db"
            require(
                directory.resolve().parent == lives.resolve() and not db.is_symlink(),
                "foreign store",
            )
            stat = db.stat()
            ident = (stat.st_dev, stat.st_ino)
            require(
                ident not in used and name not in used, "reused life store or copied launch receipt"
            )
            used.add(name)
            used.add(ident)
            trajectory, citations, residual = audit_life(directory, arm, group)
            traces.append((trajectory, citations))
            residuals += residual
        meals = [p["summary"]["meals"] for p in phases[-2:]]
        data[seed] = (traces, meals, digest(row))
    aggregate = report[-1]["result"]
    lo, mid, hi = interval([log_gain(v[1]) for v in data.values()])
    require(
        report[-1]["type"] == "result"
        and aggregate["evaluation"] == kind
        and aggregate["status"] == "complete"
        and aggregate["verdict"] == (verdict(lo, hi) if kind == "held_out" else None),
        "invalid aggregate classification or verdict",
    )
    bounds = aggregate["interval90"]
    require(
        len(bounds) == 2
        and all(
            math.isclose(x, y, abs_tol=1e-12)
            for x, y in zip(
                (lo, mid, hi), (bounds[0], aggregate["estimate"], bounds[1]), strict=True
            )
        ),
        "aggregate interval mismatch",
    )
    raw_difference = statistics.mean(v[1][0] - v[1][1] for v in data.values())
    require(
        math.isclose(raw_difference, aggregate["mean_meal_difference"], abs_tol=1e-12),
        "aggregate meal difference mismatch",
    )
    return data, residuals


def log_gain(meals):
    experienced, fresh = meals
    return math.log((experienced + 1) / (fresh + 1))


def contrast(test, base):
    rows = [
        {
            "seed": s,
            "test_meals": test[s][1],
            "base_meals": base[s][1],
            "log_difference": log_gain(test[s][1]) - log_gain(base[s][1]),
            "meal_difference": (test[s][1][0] - test[s][1][1]) - (base[s][1][0] - base[s][1][1]),
        }
        for s in base
    ]
    lo, mid, hi = interval([r["log_difference"] for r in rows])
    return {"estimate": mid, "interval90": [lo, hi], "pairs": rows}


def evaluate(bundle, replay, split, harness):
    result = {
        "split": split,
        "evaluation": "held_out" if split == "held-out" else "diagnostic",
        "status": "incomplete",
        "verdict": None,
        "errors": [],
        "contrasts": {},
    }
    try:
        manifest = json.loads((bundle / "manifest.json").read_text())
        require(
            manifest == json.loads((replay / "manifest.json").read_text())
            and manifest["split"] == split
            and manifest["harness_sha256"] == hashlib.sha256(harness.read_bytes()).hexdigest()
            and manifest["agent_sha256"] == hashlib.sha256(AGENT.read_bytes()).hexdigest(),
            "capture/replay manifest mismatch",
        )
        result["artifact_sha256"] = {k: manifest[k] for k in ("harness_sha256", "agent_sha256")}
        result["matched_control_trajectories"] = {}
        used = set()
        total = 0
        for scenario in SCENARIOS:
            arms = {}
            for arm in ARMS:
                try:
                    first, count = audit_arm(
                        bundle, scenario, arm, split, manifest["command"], used
                    )
                    second, again = audit_arm(
                        replay, scenario, arm, split, manifest["command"], used
                    )
                    require(first == second, "deterministic replay mismatch")
                    arms[arm] = first
                    total += count + again
                except (OSError, ValueError, KeyError, TypeError, IndexError, RuntimeError) as exc:
                    result["errors"].append(f"{scenario}/{arm}: {exc}")
            if len(arms) != len(ARMS):
                continue
            require(
                arms["disabled"] == arms["record"],
                f"{scenario}: disabled/record trajectory mismatch",
            )
            result["matched_control_trajectories"][scenario] = [
                {"seed": seed, "experienced_sha256": traces[0][0], "fresh_sha256": traces[1][0]}
                for seed, (traces, _, _) in arms["disabled"].items()
            ]
            result["contrasts"][scenario] = {
                "recall_vs_disabled": contrast(arms["recall"], arms["disabled"]),
                "revision_vs_recall": contrast(arms["revision"], arms["recall"]),
            }
            if scenario == "return":
                recall_lo, *_ = interval([log_gain(v[1]) for v in arms["recall"].values()])
        result["last_outcomes_reconstructed"] = total
        if not result["errors"]:
            result["status"] = "complete"
            if split == "held-out":
                bounds = result["contrasts"]["return"]["recall_vs_disabled"]["interval90"]
                result["verdict"] = verdict(*bounds)
                if result["verdict"] == "met" and recall_lo < 0.1:
                    result["verdict"] = "unclear"
    except (OSError, ValueError, KeyError, TypeError, IndexError, RuntimeError) as exc:
        result["errors"].append(str(exc))
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("split", choices=SEEDS)
    parser.add_argument("bundle", type=Path)
    parser.add_argument("replay", type=Path)
    parser.add_argument("harness", type=Path, help="independently built pinned executable")
    args = parser.parse_args()
    result = evaluate(args.bundle, args.replay, args.split, args.harness)
    print(json.dumps(result, indent=2, sort_keys=True))
    raise SystemExit(bool(result["errors"]))
