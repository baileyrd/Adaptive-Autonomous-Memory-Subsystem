# Revising the reviewed pacing lesson (#126)

Yes. In six fresh queue configurations, the approved revision saved two ticks on short jobs and kept every item on every run. Both policies met every deadline.

| Fresh condition | Pairs | Original → revised elapsed ticks (total) | Dropped items | Missed deadlines |
| --- | ---: | --- | --- | --- |
| Short jobs that fit | 3 | 7 → 5 | 0 → 0 | 0 → 0 |
| Overload | 3 | 24 → 24 | 0 → 0 | 0 → 0 |

Two short jobs improved by one tick each. The third, `film-sleeves-3`, changed action but both actions qualified at two ticks. All three overload pairs chose pacing, including a three-item job with just two free slots. Direct dispatch on those inputs dropped two, six and one items respectively. There were no regressions. These cases share queue mechanics and establish a bounded result for this offline deterministic agent.

## From experience to the next decision

The [earlier study](lesson-transfer-results.md) prevented eight buffer-drop mistakes, introduced three slower choices, and recorded a tie on `microscope-slides-5` that disagreed with its frozen key. The original archive and evaluator remain reproducible. This run imports the pinned `label-printing-5` record as a scoped experience. Its three items fit, direct took two ticks and pacing took three, both lossless and within deadline.

The revised rule is **developer-authored**. It retains the original guards and adds one condition for pacing. The actual first offer, the smaller of four and the number of items, must exceed current free slots. The proposal cites the imported counterexample and both original meter experiences, and identifies its parent in its stored claim. The native candidate API persists it separately from the approved parent. A scripted fixture reviewer validates and approves the child under the native review policy. Only approved records supply recommendations. Both versions are read back by distinct IDs after reopening SQLite.

The [protocol](lesson-revision-protocol.json) was committed at `77000f95b0f409adb16449ad6081b86383c22406` before evaluation. The proposal receives only the parent and archived observation. The evaluator later supplies identical current measurements to the original stateless matcher for both arms and commits both choices in memory for all six pairs before simulating either action. The frozen objective credits every fastest lossless on-time action.

## Replay

The [recorded trace](lesson-revision-replay.json) contains five ordered viewer events, every paired decision, both physical tick traces per input, qualifying winners, equal chosen outcomes and all measured gates. Follow `events` from the archived counterexample to the proposal, review, first fresh decision and measured outcome. On `film-sleeves-1` three free slots accommodated the three-item offer. The approved revision allowed direct dispatch and the meter recorded two ticks versus three. Open the [standalone brain viewer](AAMS-Memory-in-Motion.html#revision) and select **Lesson revision** to follow these five recorded events. Drag the cortical surface to rotate it, use Play for automatic playback, or select a stage to inspect its evidence. The HTML embeds the recorded events and runs offline.

From the repository root with Python 3.11 or 3.12:

```sh
PYTHONPATH=src python scripts/evaluate_lesson_revision.py > /tmp/aams-revision.json
cmp /tmp/aams-revision.json docs/audit/lesson-revision-replay.json
sha256sum /tmp/aams-revision.json
```

Replay SHA-256 `82ddbb20d37acab4f2173b1cf10a3fa9b9b790e37bf0ffba6e4f881400a07330`.
