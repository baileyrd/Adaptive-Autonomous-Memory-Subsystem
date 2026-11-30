"""Offline Apprentice v1 agent. Launch once per life with an empty private AAMS store."""

import argparse
import hashlib
import json
import sys
import tempfile
from datetime import UTC, datetime
from pathlib import Path

from aams.contracts import (
    BeliefProposal,
    EpistemicState,
    Evidence,
    EvidenceStatus,
    MemoryFormation,
    MemoryKind,
)
from aams.recall import CognitiveMemory, CognitiveNeed
from aams.storage import AccessContext, SQLiteMemoryStore

ARMS = ("disabled", "record", "recall", "revision")
MOVES = (("North", 1, 0, -1), ("East", 5, 1, 0), ("South", 7, 0, 1), ("West", 3, -1, 0))
EVENTS = {"Moved", "Bumped", "Hurt", "Ate", "AteNothing", "Rested"}
CELLS = {"Food", "Empty", "Hazard", "Wall"}
ACCESS = AccessContext("controller", "life", writable=True)


def valid_position(value):
    return (
        isinstance(value, dict)
        and set(value) == {"x", "y"}
        and all(type(v) is int for v in value.values())
    )


def check_sense(sense):
    if not (
        isinstance(sense, dict)
        and set(sense) == {"view", "energy", "offset"}
        and isinstance(sense["view"], list)
        and len(sense["view"]) == 9
        and all(isinstance(v, str) and v in CELLS for v in sense["view"])
        and type(sense["energy"]) is int
        and sense["energy"] >= 0
        and valid_position(sense["offset"])
    ):
        raise ValueError("invalid sense")


def check_felt(felt):
    if not (
        isinstance(felt, dict)
        and set(felt) == {"event", "energy", "slept"}
        and felt["event"] in EVENTS
        and type(felt["energy"]) is int
        and felt["energy"] >= 0
        and type(felt["slept"]) is bool
    ):
        raise ValueError("invalid felt")


def key(pos):
    return f"food-{pos['x']}-{pos['y']}"


def fallback_move(seed, sense):
    view = sense["view"]
    if view[4] == "Food":
        return "Eat", []
    moves = [m for m in MOVES if view[m[1]] not in {"Wall", "Hazard"}]
    if not moves:
        return "Rest", []
    for direction, index, _, _ in moves:
        if view[index] == "Food":
            return direction, []
    # Counter-free exploration. A fresh controller at the same observation
    # has exactly the same fallback as its experienced twin.
    observation = json.dumps([seed, sense], sort_keys=True).encode()
    fallback = moves[int.from_bytes(hashlib.sha256(observation).digest(), "big") % len(moves)][0]
    return fallback, moves


class Life:
    def __init__(self, arm, directory, seed, trace):
        self.arm = arm
        self.store = SQLiteMemoryStore(directory / "memory.db")
        self.memory = CognitiveMemory(self.store)
        self.seed = seed
        self.sequence = 0
        self.trace = trace

    def log(self, **fields):
        if self.trace:
            print(json.dumps(fields, sort_keys=True), file=self.trace, flush=True)

    def record(self, sense, action, felt):
        if self.arm == "disabled":
            return
        self.sequence += 1
        ident = f"step-{self.sequence:06}"
        eid = "ev-" + ident
        payload = json.dumps({"sense": sense, "act": action, "felt": felt}, sort_keys=True).encode()
        now = datetime.now(UTC).isoformat()
        evidence = Evidence(
            eid,
            ACCESS.scope,
            "apprentice-wire",
            ident,
            ACCESS.principal,
            now,
            now,
            EvidenceStatus.RECORDED,
            payload,
            "sha256:" + hashlib.sha256(payload).hexdigest(),
        )
        formation = MemoryFormation(
            ident,
            ACCESS.scope,
            MemoryKind.EXPERIENCE,
            (eid,),
            ACCESS.principal,
            now,
            EpistemicState.OBSERVED,
        )
        self.store.ingest(ACCESS, ident, formation, (evidence,))
        self.log(evidence=eid, action=action, sense=sense, felt=felt)
        if self.arm == "revision":
            location = key(sense["offset"])
            current = self.store.get_belief(ACCESS, location)
            # Revisit a previously observed food site. An empty square may regrow.
            present = sense["view"][4] == "Food"
            claim = "last seen stocked" if present else "last seen empty"
            if (present or current) and (current is None or current.proposal.proposition != claim):
                self.store.revise(
                    ACCESS,
                    location,
                    current.revision_id if current else None,
                    BeliefProposal(
                        claim,
                        EpistemicState.INFERRED,
                        "Latest underfoot observation",
                        now,
                        support_ids=(eid,),
                        refute_ids=current.proposal.support_ids if current else (),
                    ),
                )
                self.log(revision=location, proposition=claim, evidence=eid)

    def act(self, sense, citations):
        fallback, moves = fallback_move(self.seed, sense)
        if not moves or self.arm in ("disabled", "record") or sense["energy"] % 4:
            return fallback
        hits = self.memory.recall(
            ACCESS, CognitiveNeed(query="Ate", kinds=(MemoryKind.EXPERIENCE,), max_items=4)
        )
        x, y = sense["offset"]["x"], sense["offset"]["y"]
        for item in hits["items"]:
            eid = item["citations"][0]["evidence_id"]
            episode = json.loads(self.store.get_evidence(ACCESS, eid).payload)
            if episode["felt"]["event"] != "Ate":
                continue
            target = episode["sense"]["offset"]
            if self.arm == "revision":
                belief = self.store.get_belief(ACCESS, key(target))
                if belief and belief.proposal.proposition == "last seen empty":
                    citations.append({"veto": eid, "support": belief.proposal.support_ids})
                    self.log(veto=eid, support=belief.proposal.support_ids)
                    continue
            dx, dy = target["x"] - x, target["y"] - y
            for direction, _, mx, my in moves:
                if mx * dx + my * dy > 0:
                    citations.append({"recalled": eid})
                    self.log(recalled=eid, fallback=fallback, action=direction, sense=sense)
                    return direction
        return fallback


def serve(life, incoming, outgoing, observer=None):
    pending = None
    for line in incoming:
        msg = json.loads(line)
        if not isinstance(msg, dict) or len(msg) != 1:
            raise ValueError("expected one v1 event")
        kind, value = next(iter(msg.items()))
        if kind == "sense" and pending is None:
            check_sense(value)
            citations = []
            action = life.act(value, citations)
            if observer:
                print(
                    json.dumps({"sense": value, "act": action, "citations": citations}),
                    file=observer,
                    flush=True,
                )
            print(json.dumps({"act": action}), file=outgoing, flush=True)
            pending = value, action
        elif kind == "felt" and pending is not None:
            check_felt(value)
            if observer:
                print(json.dumps({"felt": value}), file=observer, flush=True)
            life.record(*pending, value)
            pending = None
        elif (
            kind == "heard"
            and pending is None
            and isinstance(value, dict)
            and set(value) == {"at", "voice", "word"}
            and valid_position(value["at"])
            and all(type(value[k]) is int and 0 <= value[k] <= 255 for k in ("voice", "word"))
        ):
            continue  # Silent experimental scenarios; speech has no controller policy.
        else:
            raise ValueError("unexpected v1 event or order")
    if pending is not None:
        raise ValueError("missing felt at EOF")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("arm", choices=ARMS)
    parser.add_argument("--stores", type=Path, required=True, help="parent owned by the evaluator")
    parser.add_argument(
        "--trace", action="store_true", help="write an observer-only trace per life"
    )
    parser.add_argument("seed", type=int)
    args = parser.parse_args()
    directory = Path(tempfile.mkdtemp(prefix="life-", dir=args.stores))
    trace = (directory / "trace.jsonl").open("x", encoding="utf-8") if args.trace else None
    observer = (directory / "wire.jsonl").open("x", encoding="utf-8") if args.trace else None
    try:
        if observer:
            print(
                json.dumps({"life": directory.name, "arm": args.arm, "agent_seed": args.seed}),
                file=sys.stderr,
                flush=True,
            )
        serve(Life(args.arm, directory, args.seed, trace), sys.stdin, sys.stdout, observer)
    finally:
        if observer:
            observer.close()
        if trace:
            trace.close()


if __name__ == "__main__":
    main()
