# Offline worker operating envelope

**The Potion 8M worker passed the warm latency screen and failed the cold screen.** Against worker-matched fixture-hybrid BM25, Potion added **0.33–0.87 ms warm p95** and **14.99–46.60 ms cold p95** across both partitions, modes and worker counts. Warm summed RSS was **1.19–1.28×** the worker-matched control and **2.22–3.43×** host-only fixture-hybrid BM25. In-flight shutdown, outage and stale index each returned the host's scoped lexical packet on both routes. Keep guarded BM25 live and Potion 8M offline.

The [frozen protocol](worker-envelope-protocol.md) was committed at `fa04e43`. The [timed run](https://github.com/baileyrd/Adaptive-Autonomous-Memory-Subsystem/actions/runs/46221373727) used `f61701d4cc1129e9dbaac1b1487ef988a25e16dc` on one hosted Linux AMD EPYC 9V45 runner, Python 3.12.16 and SQLite 3.45.1, pinned to two logical CPUs with a 2 GiB address-space limit per process. A prior hosted attempt produced no usable samples; the runner was made tolerant of missing cgroup v2 metadata. The timed run recorded no cgroup v2 memory limit. Each SHA-verified SQuAD dev/train partition had 3 scopes, 30 seeded records and 24 original questions. The archive records both corpus and prepared-workload hashes, both cutoffs, the query schedule, and model, tokenizer, and converted-table hashes. The Potion representation is `static/minishlab/potion-base-8M@bf8b056651a2c21b8d2565580b8569da283cab23`, version `50ccabaf8231`, 256 dimensions. Both BM25 controls explicitly request HYBRID with the historical 16-dimensional byte-bucket fixture provider. The worker-matched control encodes in the worker, and the host-only control encodes in process. The live lexical default was unmeasured.

## Cold worker start

All columns are p95 milliseconds. Each wave starts from before spawn, including provider load. A two-worker wave starts two processes together. Spawn is parent launch to the child Python entry marker. First response after ready includes the host's processing and dispatch delay. Interpreter imports, readiness transport and dispatch account for time between the measured stages. The stage percentiles are separate distributions. OS caches were uncontrolled. The cold comparator is fixture-hybrid BM25 with the same worker topology. A fully cold host-only startup was not measured.

### Dev

| Mode / workers | Route | n | Total | Spawn | Load | After ready |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| resident:1 | Fixture-hybrid BM25 | 20 | 79.67 | 7.81 | 0.07 | 2.64 |
| resident:1 | fusion | 20 | 110.36 | 7.92 | 18.77 | 2.80 |
| resident:2 | Fixture-hybrid BM25 | 40 | 124.37 | 11.22 | 0.08 | 5.80 |
| resident:2 | fusion | 40 | 146.05 | 11.39 | 24.44 | 5.97 |
| on-demand:1 | Fixture-hybrid BM25 | 20 | 77.16 | 7.64 | 0.05 | 2.38 |
| on-demand:1 | fusion | 20 | 103.99 | 8.64 | 20.89 | 2.71 |
| on-demand:2 | Fixture-hybrid BM25 | 40 | 122.96 | 11.10 | 0.08 | 4.67 |
| on-demand:2 | fusion | 40 | 143.19 | 10.93 | 24.05 | 4.72 |

### Train

| Mode / workers | Route | n | Total | Spawn | Load | After ready |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| resident:1 | Fixture-hybrid BM25 | 20 | 78.24 | 7.65 | 0.05 | 2.65 |
| resident:1 | fusion | 20 | 99.50 | 8.02 | 18.30 | 2.87 |
| resident:2 | Fixture-hybrid BM25 | 40 | 117.21 | 10.67 | 0.07 | 5.37 |
| resident:2 | fusion | 40 | 163.81 | 11.75 | 26.12 | 7.37 |
| on-demand:1 | Fixture-hybrid BM25 | 20 | 80.84 | 7.89 | 0.06 | 2.56 |
| on-demand:1 | fusion | 20 | 105.41 | 8.33 | 19.41 | 2.92 |
| on-demand:2 | Fixture-hybrid BM25 | 40 | 135.34 | 12.18 | 0.06 | 4.97 |
| on-demand:2 | fusion | 40 | 150.33 | 11.98 | 23.90 | 5.71 |

## Sustained concurrency and memory

Each warm cell ran two outstanding requests in waves for five seconds plus the final wave. No worker restarted during any warm window. CPU is cumulative host and worker CPU during that window, in seconds. RSS is KiB at the highest combined warm sample, with host and individual worker values from the same sweep. Include a sweep only when its start timestamp falls within the inclusive interval from `warm_start_ns` through `warm_start_ns + warm_ns`. Sampling read Linux `/proc/<pid>/statm` at approximately 10 ms intervals, with at most 3.01 ms between the start and end of a sweep. RSS can count shared pages in more than one process and can miss transient bursts. It is a summed RSS screen, with no PSS or cgroup charge attribution.

### Dev

| Mode / workers | Route | n | Warm p95 ms | Host / worker CPU s | Combined RSS | Host + workers |
| --- | --- | ---: | ---: | ---: | ---: | --- |
| resident:1 | Fixture-hybrid BM25 | 3020 | 3.480 | 7.18 / 0.21 | 59,172 | 32032 + 27140 |
| resident:1 | fusion | 2512 | 4.213 | 6.18 / 0.87 | 70,748 | 31716 + 39032 |
| resident:2 | Fixture-hybrid BM25 | 2876 | 3.730 | 7.13 / 0.21 | 86,204 | 32116 + 27048 + 27040 |
| resident:2 | fusion | 2576 | 4.145 | 6.35 / 1.14 | 108,816 | 31844 + 38532 + 38440 |
| on-demand:1 | Fixture-hybrid BM25 | 3004 | 3.485 | 7.19 / 0.20 | 59,332 | 32020 + 27312 |
| on-demand:1 | fusion | 2532 | 4.136 | 6.18 / 0.88 | 70,892 | 31876 + 39016 |
| on-demand:2 | Fixture-hybrid BM25 | 2862 | 3.775 | 7.16 / 0.19 | 85,448 | 32112 + 26704 + 26632 |
| on-demand:2 | fusion | 2586 | 4.106 | 6.35 / 1.16 | 109,516 | 31860 + 38784 + 38872 |
| local:0 | Fixture-hybrid BM25 | 3006 | 3.519 | 7.46 / 0.00 | 31,896 | 31896 |

### Train

| Mode / workers | Route | n | Warm p95 ms | Host / worker CPU s | Combined RSS | Host + workers |
| --- | --- | ---: | ---: | ---: | ---: | --- |
| resident:1 | Fixture-hybrid BM25 | 2966 | 3.552 | 7.17 / 0.20 | 59,408 | 32096 + 27312 |
| resident:1 | fusion | 2488 | 4.256 | 6.14 / 0.88 | 70,800 | 31796 + 39004 |
| resident:2 | Fixture-hybrid BM25 | 2818 | 3.853 | 7.12 / 0.20 | 86,032 | 32144 + 26968 + 26920 |
| resident:2 | fusion | 2470 | 4.373 | 6.30 / 1.18 | 108,964 | 31912 + 38548 + 38504 |
| on-demand:1 | Fixture-hybrid BM25 | 2970 | 3.523 | 7.19 / 0.17 | 59,144 | 31976 + 27168 |
| on-demand:1 | fusion | 2412 | 4.393 | 6.14 / 0.88 | 70,768 | 31792 + 38976 |
| on-demand:2 | Fixture-hybrid BM25 | 2824 | 3.773 | 7.16 / 0.21 | 85,348 | 31976 + 26660 + 26712 |
| on-demand:2 | fusion | 2558 | 4.186 | 6.34 / 1.14 | 108,944 | 31948 + 38524 + 38472 |
| local:0 | Fixture-hybrid BM25 | 2970 | 3.548 | 7.44 / 0.00 | 31,896 | 31896 |

Before worker spawn, reopened host RSS was 28,784–29,040 KiB across the measured cells. In fusion cells, adding a second worker raised warm combined peak by 38,068–38,624 KiB, consistent with the roughly 38,000–39,000 KiB of RSS charged to each warm Potion worker. Whole-cell peaks including startup ranged from 74,036 to 121,000 KiB for fusion and 59,144 to 86,204 KiB for worker-matched fixture-hybrid BM25. Their matched ratios stayed below 2×. The measured comparisons pass the ≤5 ms and ≤2× screens in worker-matched warm cells and exceed the +5 ms screen in worker-matched cold cells. Fusion exceeds 2× warm RSS against the host-only fixture-hybrid control, whose warm peak is 31,896 KiB in each split. Later sweeps raised the earlier denominator and understated this ratio. Cold and warm cost against the live lexical default remain unmeasured.

## Build and index footprint

The serving archive's `build_peak_kib`, `reopened_host_peak_kib` and worker lifetime `peak_kib` fields used process accounting that can inherit pre-exec high water. These are excluded from the conclusions. The sampled reopened host-plus-worker footprints above come from live RSS. The [build-only recovery](https://github.com/baileyrd/Adaptive-Autonomous-Memory-Subsystem/actions/runs/46221613861) used exec-local Linux `VmHWM` on a separate AMD EPYC 7763 runner with both routes matched there. It did not repeat the serving benchmark. All reference packets matched the original archived run byte-for-data. Build elapsed time covers fixture ingestion and index creation after model load. Index bytes count SQLite representation table and index pages; vector bytes count the stored vector payloads only.

| Split | Route | Build peak KiB | Build ms | Index bytes | Vector bytes | Full DB bytes |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| dev | Fixture-hybrid BM25 | 29,432 | 61.6 | 28,672 | 3,456 | 204,800 |
| dev | fusion | 47,208 | 125.3 | 126,976 | 55,296 | 303,104 |
| train | Fixture-hybrid BM25 | 29,516 | 57.7 | 28,672 | 3,456 | 212,992 |
| train | fusion | 47,016 | 129.5 | 126,976 | 55,296 | 311,296 |

## Request parity and fallback

All **480 cold**, **49,450 warm** and **36 priming** requests matched their own route's in-process reference, with zero failed or dropped requests. A successful sample references the exact stored reference packet by its query index. The two routes are allowed to return different rankings. The host validates evidence IDs against the authorized fixture rows and both cutoffs. Native packets also validate source fields and digests. Fusion packets retain the existing research ID-only shape.

Each fault ran on both routes and both partitions. The controller terminated a worker only after it acknowledged the in-flight query. A separate outage probe denied dispatch to an absent worker. A future same-scope append made the host index stale before dispatch, and the host rejected it without starting a worker. All 12 fault requests returned the same full canonical lexical packet as direct fallback under that request, with no failed or dropped requests. Future records were excluded, and an unrelated scope returned an empty result. Both on-demand routes replaced the worker after the idle threshold and preserved the packet. Expiry is checked at dispatch, so an idle worker can remain resident until the next request. Mid-request index mutation, malicious worker binaries, OS-level egress isolation and production traffic were outside this bounded experiment.

## Issue reconciliation

| Issue | Verified or measured failure | Disposition |
| --- | --- | --- |
| [#107](https://github.com/baileyrd/Adaptive-Autonomous-Memory-Subsystem/issues/107) | Measured spawned and resident placement, cold/warm p95, model load and spawn, fixed host plus incremental worker RSS and two simultaneous requests. Verified lazy idle expiry, bounded shutdown/outage and stale fallback. Cold added p95 exceeded 5 ms. | Bounded criteria have evidence and can close after review and merge. Proactive idle reclamation, longer traffic and production failure modes remain unmeasured. |
| [#108](https://github.com/baileyrd/Adaptive-Autonomous-Memory-Subsystem/issues/108) | Matched pinned compact route and fixture-hybrid BM25 on one serving host, with fresh processes, distinct specs, verified packet parity, CPU, warm and cold p95, and matched build-phase evidence. Warm RSS exceeded 2× the host-only fixture-hybrid control. | Bounded comparison can close after review and merge. Deployment cost against the live lexical default remains unmeasured. |
| [#110](https://github.com/baileyrd/Adaptive-Autonomous-Memory-Subsystem/issues/110) | The remaining [ADR-0012](../adr/0012-v1-retrieval-architecture.md) operating questions have bounded measurements and negative results. | Eligible to close after evidence review and prerequisite disposition. No canary or additional model-decision trial was run. |

## Replay and raw evidence

[Timed archive](worker-envelope-raw.json.gz) SHA-256 `b359f60d33523a39108799e8ddbb73732cb424e662acaa77322776dddc324477`. [Build archive](worker-envelope-build.json.gz) SHA-256 `f7ff1e6ce2f00fa6c221e235e586ae18e4cd929dc81fdfa22eef04824394b8df`. Build source `bba9c2e3ba91892296b7de68eb3cece5accd5726`. The build archive includes SQLite version and representation-schema SHA-256. Use the exact source revisions above for byte-level recipe inspection. Timing, process IDs, RSS and request sample counts vary by host and run. The replay CLI exits nonzero on incomplete runs. The manual workflow compresses and uploads any partial report. A completed run can exceed a budget while remaining valid evidence.

On Linux, stage the two SQuAD files from commit `eee5fdbf62f8613a7812b03419e6b29617b74fd1` using the [manual workflow](../../.github/workflows/worker-envelope.yml). Run the following from the repository root. Add `--build-only` to reproduce only corrected phase attribution.

```sh
export PYTHONPATH=src PYTHONHASHSEED=0
python scripts/prepare_static_embedder.py potion-base-8m /tmp/aams-envelope/potion
timeout 12m python scripts/benchmark_worker_envelope.py \
  --dev /tmp/aams-envelope/dev.json --train /tmp/aams-envelope/train.json \
  --model /tmp/aams-envelope/potion --output /tmp/aams-envelope/raw.json
gzip -dc docs/audit/worker-envelope-raw.json.gz | jq '.partitions.dev.routes.fusion.lifecycle'
```
