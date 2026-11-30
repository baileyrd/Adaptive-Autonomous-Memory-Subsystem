"""Replay the single frozen model response and its native candidate review offline."""

import json
import sys
import tempfile
from hashlib import sha256
from pathlib import Path

from aams.learning import CandidateState, CandidateTransitionRequest, LearningCandidate
from aams.storage import AccessContext, SQLiteMemoryStore
from evaluate_learning import TIME, seed
from evaluate_lesson_revision import (
    ARCHIVE,
    ARCHIVE_HASH,
    AUDIT,
    COUNTER,
    PROTOCOL_HASH,
    READER,
    packet,
    pinned,
)
from evaluate_lesson_transfer import LESSON_ID, SCOPE, build_memory, encoded

TRIAL = AUDIT / "model-proposal"
CANDIDATE = "model-queue-pacing-126"
PINS = {
    "protocol.json": "24d3ee21711cebe65d77b41d48ba9e86e3c6a27fb36ab1891b695b55082b43eb",
    "settings.json": "fade8ec9715c5fe8e384029c3a920771aeba1123c47bbb7715100af9667ab41f",
    "input.txt": "dce2c1aeaa780dad21c6e47dc11bd029ae215745d0269f775e18180181a2d434",
    "response.txt": "273c292c5c0470cabf90e86a5451334de876796fe8be7ab5e8ab5180dfb02725",
    "completion.json": "7a35f84eed4f9873e11911c7c8cdf90943bc0cf511ead37f5948999508746ab3",
}


def fresh_cases(archive, protocol):
    fields = protocol["fields"]
    prior = [r["task"]["configuration"] for r in archive["rows"]]
    prior.extend(r["observation"]["configuration"] for r in archive["memory"]["A"]["observed"])
    old = {tuple(config[f] for f in fields) for config in prior}
    revision = pinned("lesson-revision-protocol.json", PROTOCOL_HASH)
    if revision["fields"] != fields:
        raise ValueError("Configuration field order changed")
    old.update(tuple(values) for _, _, values in revision["cases"])
    cases = [tuple(values) for _, _, values in protocol["cases"]]
    if old.intersection(cases) or len(set(cases)) != len(cases):
        raise ValueError("Duplicate frozen configuration")
    return len(cases)


def replay(path):
    files = {name: (TRIAL / name).read_bytes() for name in PINS}
    for name, data in files.items():
        if sha256(data).hexdigest() != PINS[name]:
            raise ValueError(f"Changed trial artifact: {name}")
    raw = files["response.txt"].decode()
    completion = json.loads(files["completion.json"])
    if len(completion["choices"]) != 1 or completion["choices"][0]["text"] != raw:
        raise ValueError("Response differs from sole completion")
    reply = json.loads(raw)
    archive = pinned(ARCHIVE, ARCHIVE_HASH)
    frozen_count = fresh_cases(archive, json.loads(files["protocol.json"]))

    build_memory(path)
    store = SQLiteMemoryStore(path)
    parent = store.get_candidate(READER, LESSON_ID)
    if not packet(parent):
        raise ValueError("Baseline is unavailable")
    row = next(r for r in archive["rows"] if r["id"] == COUNTER)
    seed(
        store,
        {
            "evidence": [
                (
                    COUNTER,
                    SCOPE,
                    "archive-importer",
                    "label-printing-cell",
                    f"{ARCHIVE}#rows[id={COUNTER}]",
                    encoded(row).decode(),
                )
            ]
        },
    )
    required = (*parent.proposal.support_ids, COUNTER)
    model = json.loads(files["settings.json"])["model"]
    author = AccessContext(model, SCOPE, True)
    # Exact algebraic mapping of the single pinned response for the existing matcher.
    if reply["decision"] != "propose" or reply["condition"] != "drain < items":
        raise ValueError("Response differs from the audited translation")
    rule = json.loads(parent.proposal.claim)
    rule["conditions"].append(["drain_minus_items", "lt", 0])
    claim = dict(
        **rule,
        derived_measurement={"drain_minus_items": "drain - items"},
        parent=LESSON_ID,
        response_sha256=PINS["response.txt"],
        condition=reply["condition"],
    )
    candidate = LearningCandidate(
        CANDIDATE, SCOPE, author.principal, encoded(claim).decode(), TIME, tuple(reply["citations"])
    )
    store.create_candidate(author, "model-first-response", candidate)
    pending = store.get_candidate(READER, CANDIDATE)
    if pending.state is not CandidateState.PROPOSED or packet(pending) is not None:
        raise ValueError("Proposal was eligible before review")

    missing = sorted(set(required) - set(pending.proposal.support_ids))
    if not missing:
        raise ValueError("Recorded citation rejection cannot be reproduced")
    reviewer = AccessContext("model-trial-fixture-reviewer", SCOPE, True, True)
    reason = "Missing required evidence ID in citations: " + ", ".join(missing)
    request = CandidateTransitionRequest(
        CANDIDATE, SCOPE, pending.state, CandidateState.REJECTED, reviewer.principal, reason, TIME
    )
    store.decide_candidate(reviewer, "citation-review", pending.version, request)
    store = SQLiteMemoryStore(path)
    store.verify_integrity()
    reviewed = store.get_candidate(READER, CANDIDATE)
    if (
        reviewed.state is not CandidateState.REJECTED
        or packet(reviewed) is not None
        or store.get_candidate(READER, LESSON_ID) != parent
    ):
        raise ValueError("Persisted review or parent changed")
    (decision,) = reviewed.history
    events = [
        dict(
            stage="Evidence",
            model=model,
            prompt=files["input.txt"].decode(),
            sources={key: store.get_evidence(READER, key).digest for key in required},
        ),
        dict(
            stage="Proposal",
            candidate=CANDIDATE,
            parent=LESSON_ID,
            response=raw,
            cited=list(reviewed.proposal.support_ids),
            stored_claim=json.loads(reviewed.proposal.claim),
            state=pending.state.value,
            eligible=False,
        ),
        dict(
            stage="Review",
            reviewer=decision.request.actor,
            version=decision.version,
            state=reviewed.state.value,
            reason=decision.request.rationale,
            eligible=False,
        ),
    ]
    return dict(
        events=events,
        pins=PINS,
        model_usage=completion["usage"],
        frozen_pairs=frozen_count,
        evaluated_pairs=0,
        downstream=None,
        disposition="rejected",
        settings=json.loads(files["settings.json"]),
    )


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        result = replay(Path(tmp) / "ledger.db")
    sys.stdout.buffer.write((json.dumps(result, indent=2, sort_keys=True) + "\n").encode())
