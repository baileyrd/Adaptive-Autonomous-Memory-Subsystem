"""Replay a developer-authored pacing revision through the offline candidate ledger."""

import json
import sys
import tempfile
from hashlib import sha256
from pathlib import Path

from aams.learning import CandidateState, LearningCandidate
from aams.storage import AccessContext, SQLiteMemoryStore
from evaluate_learning import TIME, review, seed
from evaluate_lesson_transfer import (
    LESSON_ID,
    RATES,
    SCOPE,
    build_memory,
    encoded,
    simulate,
    winners,
)
from lesson_transfer_policy import choose

AUDIT = Path(__file__).resolve().parents[1] / "docs/audit"
ARCHIVE = "lesson-transfer-replay.json"
ARCHIVE_HASH = "72e1b17329119ed798563ac9b52e1e8e176f5c459f8a9d4a7b9c902858065d6b"
PROTOCOL_HASH = "bc9e5db5655ed8736c1ab00fead198cd2682ff47122dbd85d782c4e98458941b"
COUNTER = "label-printing-5"
REVISED = LESSON_ID + "-v2"
READER = AccessContext("offline-agent", SCOPE)


def pinned(name, expected):
    data = (AUDIT / name).read_bytes()
    if sha256(data).hexdigest() != expected:
        raise ValueError(f"Frozen input changed: {name}")
    return json.loads(data)


def packet(record):
    if record.state is not CandidateState.APPROVED:
        return None
    claim = json.loads(record.proposal.claim)
    return {"recommendations": [{**claim, "sources": record.proposal.support_ids}]}


def propose_revision(store, parent, evidence):
    # The structured rule is supplied by the developer. Only archived experience
    # enters this function. The native ledger validates its scoped support links.
    row = json.loads(evidence.payload)
    first = row["measured"]["direct"]["ticks"][0]
    if first["accepted"] != first["offered"] or winners(row["measured"]) != ["direct"]:
        raise ValueError("Archived outcome does not support this narrowing")
    rule = json.loads(parent.proposal.claim)
    rule["conditions"].append(["offer_excess", "ge", 1])
    rule.update(parent=parent.proposal.candidate_id, authorship="developer-authored")
    author = AccessContext("offline-rule-developer", SCOPE, True)
    candidate = LearningCandidate(
        REVISED,
        SCOPE,
        author.principal,
        encoded(rule).decode(),
        TIME,
        (*parent.proposal.support_ids, evidence.evidence_id),
    )
    store.create_candidate(author, "propose-v2", candidate)
    return candidate


def prepare(path):
    build_memory(path)
    archive = pinned(ARCHIVE, ARCHIVE_HASH)
    row = next(row for row in archive["rows"] if row["id"] == COUNTER)
    store = SQLiteMemoryStore(path)
    parent = store.get_candidate(READER, LESSON_ID)
    locator = f"docs/audit/{ARCHIVE}#rows[id={COUNTER}]"
    seed(
        store,
        {
            "evidence": [
                (
                    COUNTER,
                    SCOPE,
                    "archive-importer",
                    "label-printing-cell",
                    locator,
                    encoded(row).decode(),
                )
            ]
        },
    )
    evidence = store.get_evidence(READER, COUNTER)
    candidate = propose_revision(store, parent, evidence)
    pending = store.get_candidate(READER, REVISED)
    if packet(pending) is not None:
        raise ValueError("Unapproved proposal exposed to the actor")
    reviewer = AccessContext("revision-fixture-reviewer", SCOPE, True, True)
    if not review(store, candidate, reviewer):
        raise ValueError("Revision failed fixture review")

    store = SQLiteMemoryStore(path)
    store.verify_integrity()
    original = store.get_candidate(READER, LESSON_ID)
    revised = store.get_candidate(READER, REVISED)
    if original != parent or not packet(original) or not packet(revised):
        raise ValueError("Approved lesson history unavailable after restart")
    events = [
        dict(
            stage="counterexample",
            case=COUNTER,
            source=locator,
            digest=evidence.digest,
            original_decision=row["decisions"]["B"],
            measured=row["measured"],
        ),
        dict(
            stage="proposal",
            id=REVISED,
            proposer=candidate.proposer,
            rule=json.loads(candidate.claim),
            evidence=candidate.support_ids,
            state=pending.state.value,
            eligible=False,
        ),
        dict(
            stage="review",
            id=REVISED,
            method="scripted native fixture review",
            history=[
                dict(
                    version=d.version,
                    state=d.request.to_state.value,
                    actor=d.request.actor,
                    rationale=d.request.rationale,
                )
                for d in revised.history
            ],
        ),
    ]
    return {"original": packet(original), "revised": packet(revised)}, events


def evaluate(path):
    memory, events = prepare(path)
    protocol = pinned("lesson-revision-protocol.json", PROTOCOL_HASH)
    rows = []
    for case, condition, values in protocol["cases"]:
        config = dict(zip(protocol["fields"], values, strict=True))
        headroom = config["capacity"] - config["occupied"]
        offer = min(RATES["direct"], config["items"])
        task = {"configuration": {**config, "offer_excess": offer - headroom}}
        rows.append(
            dict(
                case=case,
                condition=condition,
                config=config,
                offer=offer,
                headroom=headroom,
                decisions={arm: choose(task, p) for arm, p in memory.items()},
            )
        )

    totals = {
        arm: {
            group: dict(dropped=0, elapsed=0, missed=0, delay=0) for group in ("short", "overload")
        }
        for arm in memory
    }
    regressions = []
    for row in rows:
        outcomes = {action: simulate(row["config"], action) for action in RATES}
        best = winners(outcomes)
        row.update(measured=outcomes, winners=best, scores={})
        for arm, decision in row["decisions"].items():
            action = decision["action"]
            m = outcomes[action]
            qualifies = m["deadline_met"] and m["dropped"] == 0
            delay = m["elapsed"] - outcomes[best[0]]["elapsed"] if qualifies else 0
            score = dict(
                dropped=m["dropped"],
                elapsed=m["elapsed"],
                missed=int(not m["deadline_met"]),
                delay=delay,
            )
            row["scores"][arm] = score
            for key, value in score.items():
                totals[arm][row["condition"]][key] += value
        a, b = row["scores"].values()
        worse = [metric for metric in a if b[metric] > a[metric]]
        if worse:
            regressions.append(dict(case=row["case"], increased=worse))
        row["equal_chosen_outcomes"] = a == b
        if row["case"] == protocol["replay_case"]:
            events.extend(
                [
                    dict(
                        stage="next decision",
                        case=row["case"],
                        config=row["config"],
                        offer=row["offer"],
                        headroom=row["headroom"],
                        decisions=row["decisions"],
                        candidate=REVISED,
                    ),
                    dict(
                        stage="measured outcome",
                        case=row["case"],
                        measured=outcomes,
                        scores=row["scores"],
                        winners=best,
                    ),
                ]
            )
    gates = dict(
        less_short_delay=totals["revised"]["short"]["delay"] < totals["original"]["short"]["delay"],
        overload_protected=totals["revised"]["overload"]["dropped"] == 0,
        no_new_drops=all("dropped" not in r["increased"] for r in regressions),
        no_new_misses=all("missed" not in r["increased"] for r in regressions),
    )
    return dict(
        run="Offline deterministic-agent run",
        archive_sha256=ARCHIVE_HASH,
        protocol_sha256=PROTOCOL_HASH,
        events=events,
        cases=rows,
        totals=totals,
        regressions=regressions,
        gates=gates,
        success=all(gates.values()),
    )


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as directory:
        result = evaluate(Path(directory) / "memory.db")
        sys.stdout.buffer.write(
            (json.dumps(result, sort_keys=True, indent=2) + "\n").encode("utf-8")
        )
