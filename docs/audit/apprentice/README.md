# Can experience improve the same controller's behavior?

On two smoke seeds, episodic recall averaged two extra meals on return to A and two fewer after food relocation, relative to a fresh instance of the same arm. Both nominal 90% intervals cross zero. Memory changed actions in both worlds. These diagnostics establish protocol integration and permit failure analysis; whether AAMS improves held-out behavior remains open.

| Arm | A/B/A return, experienced/fresh meals by seed | Paired gain, nominal 90% interval | Moved food, experienced/fresh meals by seed | Paired gain, nominal 90% interval |
|---|---|---|---|---|
| Disabled | 11/11, 19/19 | 0%, [0, 0] | 7/7, 10/10 | 0%, [0, 0] |
| Record only | 11/11, 19/19 | 0%, [0, 0] | 7/7, 10/10 | 0%, [0, 0] |
| Ranked episodic recall | 8/8, 20/16 | +11.1%, [−6.6%, +32.2%] | 8/8, 10/14 | −14.4%, [−33.6%, +10.5%] |
| Recall plus belief revision | 11/11, 19/19 | 0%, [0, 0] | 7/7, 10/10 | 0%, [0, 0] |

Columns pair seeds 101 and 102. The comparison is within each arm because each arm generates its own training trajectory. The eight raw JSONL files contain the original schema-2 plan, every phase, seed, latency, censor flag, energy, meal, hurt, bump, sleep, status and aggregate interval. All 16 seed trials completed with null verdicts. Across both scenarios the disabled and record-only phase records matched exactly. No held-out or tuning seeds were used.

**Behavior beyond meals.** On moved-food seed 102 the experienced recall controller ate first at step 5 versus 32 for fresh, yet obtained 10 versus 14 meals and slept four versus two times. On return seed 102 it obtained 20 versus 16 meals, averaged 56.4 versus 48.8 energy, and slept zero versus two times. Neither recall arm incurred a collision or hazard in those evaluation windows. Time to first meal is a censored proxy for reacquisition; energy is mean observed level, not a metabolic budget or internal knowledge score. The harness cannot identify adaptation rate without a matched no-relocation trajectory.

**How memory affected a decision.** On the seed-101 return, the experienced controller selected a prior meal 92 times; 84 choices differed from its memory-free fallback. All selected episodes originated in training A, none in B. At step 514 it selected episode 2 and moved south instead of east. The next felt event confirmed movement. After relocation on seed 101, 82 choices changed and 96 selections referenced pre-change meals. An old source may still be useful; its age or world of origin alone does not prove a wrong retrieval. The revision arm vetoed 488 candidates in that moved-food window, selected none and matched baseline performance. A last-observed-empty veto can also suppress regrown sites. The observer counted zero repeated (offset, action, adverse event) signatures in these four captured evaluation windows. This is a narrow error measure. Ground-truth context recognition and true site obsolescence are unmeasured.

Files ending in `life101.jsonl.gz` contain the captured experienced-life observer traces for both enabled variants on seed 101. The `trace101.json` extracts link cited evidence, fallback and selected actions, subsequent outcomes, and an example of the evidence behind a veto. V1 terminates the process after sending the last outcome without a commit acknowledgement. These traces include the final decision when logged and 255 durably recorded evaluation outcomes; the evaluator independently scored all 256. Last-outcome durability would require an upstream graceful-close or acknowledgement contract. The same process persists across training phase boundaries.

## Implementation boundary

- **Controller:** immediately eats underfoot food and approaches visible adjacent food. Otherwise walks through safe cardinal neighbors. Its fallback hashes only the permitted observation and fixed launch seed. There is no mutable RNG, phase counter in the policy, learned weight, hidden context label, world seed, or separate internal map. At energy divisible by four, a retrieved meal may direct one step toward its historical wake-relative position. These are supplied designer priors. One visible layout can produce the same coordinates in several worlds.
- **Adapter:** validates v1 order and fields, forwards action replies to stdout, pairs the previous sense/action with felt (including sleep) and assigns monotonically numbered episode IDs. Heard is accepted and ignored by this controller. Malformed events fail the process. An optional per-life JSONL trace is evaluator output and is never read back. Local IDs break ranking ties deterministically; canonical timestamps reflect actual ingest time and differ across replays.
- **AAMS:** scoped SQLite evidence ingestion and experience formations, BM25 via CognitiveMemory, scoped reread of the original cited evidence, and optional append-only revisions. The disabled arm allocates an empty store and bypasses memory. Record-only writes identical observations but supplies no recall. Recall retrieves up to four meal-associated episodes. Revision additionally records a scoped proposition for prior food sites on changed underfoot observations, links support and refutation, and vetoes targets last observed empty. The controller supplies this inference rule. Stored evidence remains immutable. No claim of autonomous rule induction, truth adjudication, or independently confirmed consolidation follows.
- **Isolation:** each launch atomically creates a unique private subdirectory in the evaluator's scratch parent, including empty disabled lives and replays. The parent should be a dedicated private directory outside shared production storage. Only that life opens its database. Store and trace paths are never policy inputs. The harness directly terminates children, so the owning evaluator retains or cleans the scratch parent after trials. A sentinel subprocess test observes the stored record across sleep, then inspects independent running fresh and replay processes before either receives its first outcome.
- **Costs:** Linux x86-64, Python 3.12.14, SQLite 3.53.1, rustc 1.100.1 release build. For (return, moved-food) elapsed seconds were (0.59, 0.49) disabled, (4.73, 3.40) record, (16.68, 9.78) recall and (27.90, 13.55) revision. Child-process high-water RSS on Linux ranged from 16128 to 19712 KiB (`resource.getrusage(RUSAGE_CHILDREN).ru_maxrss` per harness invocation; not summed concurrent RSS). Tracing was on, other validation ran on the machine, and timings are single samples. None is an acceptance measure.

## Reproduce

AAMS base `385d527a1994194fed68f5c2d71d3e6b5c27c96c`; adapter and registration commit `11de1e25fa6216b52430c022e995261ddbc322b1`. Use the PR head for tests and evidence. Install AAMS into the interpreter itself because the harness sanitizes the child environment. From the AAMS repository root, with a sibling Apprentice-AI clone:

```sh
git -C ../Apprentice-AI worktree add --detach ../apprentice-pinned ee21dc026312032b75722b1c7b16b60600522495
(cd ../apprentice-pinned && cargo build --locked --release --bin behavior)
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -e '.[mcp]' ruff==0.14.6
export APPRENTICE_BEHAVIOR="$(cd ../apprentice-pinned && pwd)/target/release/behavior"
for s in return moved-food; do
  (cd ../apprentice-pinned && "$APPRENTICE_BEHAVIOR" "$s" smoke -- python3 examples/plug/random_agent.py > "/tmp/fixture-$s.jsonl" && diff -u "docs/behavior/$s.jsonl" "/tmp/fixture-$s.jsonl") || exit 1
done
mkdir -m 700 .behavior-stores
for arm in disabled record recall revision; do
  for s in return moved-food; do
    "$APPRENTICE_BEHAVIOR" "$s" smoke -- python scripts/apprentice_agent.py "$arm" --stores .behavior-stores --trace > "/tmp/$arm-$s.jsonl" || exit 1
    diff -u "docs/audit/apprentice/$arm-$s.jsonl" "/tmp/$arm-$s.jsonl" || exit 1
  done
done
gzip -dc docs/audit/apprentice/recall-return-life101.jsonl.gz > /tmp/life101.jsonl
python scripts/inspect_apprentice_trace.py return /tmp/life101.jsonl | diff -u docs/audit/apprentice/recall-return-trace101.json -
ruff format --check src tests scripts
ruff check src tests scripts
python -m compileall -q src tests scripts
PYTHONPATH=src python -m unittest discover -s tests -v
python -m aams.demo
```

The real-harness integration test requires APPRENTICE_BEHAVIOR. The direct process, storage isolation, disabled-control, revision, malformed-input and replay tests also run without that variable. See the [registered design](plan.md) for the held-out decision rule and [capability matrix](capabilities.md) for testable next steps.

Local validation reproduced the upstream random-agent fixture for both scenarios and replayed all eight AAMS reports byte-for-byte. The disabled counterfactual test feeds each captured seed-101 sensory sequence through the real disabled adapter and checks the fallback at every completed step. Each pair of traces thus supplies same-input decision attribution even when the live trajectories of the two arms diverge. The MCP demo on both supported Python versions verified restart, observation digest, historical and current belief, provenance links and denied cross-scope access.

### Reproduce the control and attribution audit

With the installed AAMS interpreter active and APPRENTICE_BEHAVIOR pointing to the executable built from the pinned upstream revision, run from the repository root:

```sh
python scripts/capture_apprentice.py "$APPRENTICE_BEHAVIOR" smoke /tmp/apprentice-primary
python scripts/capture_apprentice.py "$APPRENTICE_BEHAVIOR" smoke /tmp/apprentice-replay
python scripts/evaluate_apprentice.py smoke /tmp/apprentice-primary /tmp/apprentice-replay "$APPRENTICE_BEHAVIOR"
```

Both destinations must be new. Use the same interpreter, adapter and harness build in both runs. Raw traces and databases are retained for audit. The [smoke gate report](control-gates-smoke.json) contains paired mechanism contrasts, per-seed meal differences, the number of terminal outcomes reconstructed, and the diagnostic disposition. Reconstruction counts may vary with process termination timing. The [registration](plan.md) defines the gate and residual calculation. The original eight JSONL reports above remain the first smoke results.
