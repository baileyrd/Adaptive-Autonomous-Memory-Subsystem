# Reproduce the analysis from the evidence archive

Use the research PR revision for the observer analysis and figures. The experimental AAMS source tree is pinned at merge 166840a66fb9fcb2f00a332a3c4650f7c4f8f9d0; it is identical to reviewed head 0a90f6150032be9173b2bdaf5deb775b7fd03286. The Apprentice simulator is ee21dc026312032b75722b1c7b16b60600522495. The [freeze](frozen-manifest.json) records source hashes, release executable, Cargo lock, Python package versions, platform, criteria and descriptive reporting choices.

1. Install AAMS into the interpreter itself using the recorded versions. The child process inherits PATH only. Check out the frozen sources and verify their digests. Use a copy of the capture bundles for analysis because opening an existing SQLite store can process a journal left by a terminated agent.
2. Extract the primary and replay archives into the same empty directory. Preserve the separate life directories, launch receipts, wire logs, SQLite databases, and any sidecars. Replay is a separate verification run. Each captured manifest contains the original absolute command and is evidence; leave it as recorded.
3. Compare the archived executable digest with the freeze. Run the existing evaluator with the held-out split against the two complete captures. It prints the registered result and returns a nonzero status if integrity checks fail.
4. For a complete gate report, run the observer analyses below. Use the archived data for re-analysis of this experiment. New model development and tuning should use separate seeds.

The [archived evidence and checksums](https://github.com/baileyrd/Adaptive-Autonomous-Memory-Subsystem/tree/9dadc632a84575faf548e5cc64c4cc082c30b37f) include the executable and all 18 compressed bundles and manifests.

Run from the AAMS repository root and replace ARCHIVE with the extracted data path. The plotting environment uses NumPy and Matplotlib separately from the controller.

```sh
out=docs/audit/apprentice/first-held-out
mkdir -p /tmp/aams-formal-review
python scripts/evaluate_apprentice.py held-out ARCHIVE/primary ARCHIVE/replay ARCHIVE/behavior > /tmp/aams-formal-review/evaluator.json
diff -u "$out/evaluator.json" /tmp/aams-formal-review/evaluator.json
python "$out/analyze.py" ARCHIVE/primary ARCHIVE/replay /tmp/aams-formal-review/evaluator.json /tmp/aams-formal-review
python "$out/figures.py" /tmp/aams-formal-review
python "$out/verify_terminal.py" ARCHIVE/primary ARCHIVE/replay > /tmp/aams-formal-review/physics-check.json
diff -u "$out/physics-check.json" /tmp/aams-formal-review/physics-check.json
```

Original collection used the following two commands, launched concurrently with distinct new bundle parents. This records the procedure for audit; the original seed block is spent. Each command delegates to the accepted collector with its unchanged arm order, action budget and controller seed. Trial records and failures are written incrementally; no partial trial was replaced by a later one.

```sh
python scripts/capture_apprentice.py PINNED_BEHAVIOR held-out PRIMARY
python scripts/capture_apprentice.py PINNED_BEHAVIOR held-out REPLAY
```

Primary and replay results can be compared directly. Process directory names, timestamps, terminal delivery timing, SQLite file bytes, and resource samples can differ across independently launched captures. The evaluator normalizes only quantities specified by the registered gate; it reconstructs a missing terminal outcome on the evaluator side, and rejects missing interior events. The independent simulator score and the durable final write are distinct observations.
