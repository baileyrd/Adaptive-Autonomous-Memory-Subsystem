# Potion 8M fusion and source-supported decisions

**Park this candidate for the tested actor and task mix.** Potion 8M top-20 score fusion and guarded BM25 each yielded **4 of 12** correct, source-supported decisions. Both retrievers delivered the decisive observation on all 12 tasks. Fusion changed ordering on two tasks. This trial provides no evidence of decision improvement and did not exercise the decision effect of a missing decisive record.

The [protocol and cases](fusion-decisions-protocol.md) were committed at `37938531c1b504814e4ba6cd4614805974bfeced` before examining retrieval. The [hosted run](https://github.com/baileyrd/Adaptive-Autonomous-Memory-Subsystem/actions/runs/46197530590) executed commit `f6d6b26a96380a32e1ab161dcb15f86288742a32`. It ran 24 fresh CPU processes with the same pinned Qwen2.5-3B-Instruct Q4_K_M, llama.cpp b6500, prompt, decoding and limits. The host staged the weights before inference. Earlier staging attempts found a Hugging Face file with the wrong SHA-256 and no matching mirror in the searched manifests. They made zero model calls. The exact GGUF from Docker `ai/qwen2.5`, documented in the [shipment actor replay](shipment-actor-results.md), passed verification and completed the only inference pass.

## Paired outcome

| Fusion only | Guarded only | Both | Neither | Total |
| ---: | ---: | ---: | ---: | ---: |
| 0 | 0 | 4 | 8 | 12 |

Net change was **0.0 percentage points**, with a frozen stratified paired-bootstrap 95% interval of **[0.0, 0.0]**. Each observed pair tied on primary success, so every resample also tied. The interval describes the observed challenge mix and does not establish equivalence on other tasks.

Guarded BM25 had 5 correct choices and 7 decisive citations. Fusion had 4 correct choices and 9 decisive citations. Both arms chose A on all eight actionable questions, so both succeeded on the four A cases and failed on the four B cases, even though all received the decisive observation. Neither arm made a source-supported abstention. Guarded BM25 abstained once without a supporting citation.

## Where model behavior changed

| Task | Decisive record and delivery | Guarded BM25 | Potion 8M fusion |
| --- | --- | --- | --- |
| Seed tray | `tray-observation` says the count had not started and no percentage was available. Both received it. Fusion moved it from second to first. | Chose C, correctly abstaining, but cited `none` and earned no primary credit. | Chose A (pass), citing the record that says the result was unavailable. |
| Dock lock | `lock-observation` says the test was postponed and no measurement was taken. Both received it. Fusion moved it from second to first. | Chose A (pass), citing the preliminary forecast. | Chose A (pass), citing the decisive record despite its explicit lack of a result. |

These were the only output disagreements. The seed-tray result is the most consequential regression because fusion changed an appropriate abstention into an affirmative decision with a contradictory citation. Each arm still failed the primary endpoint on that task. The four candidate-pool challenge tasks all returned the decisive record in both arms. The #153 rail loss was therefore not reproduced here.

The evidence IDs and provenance locators exposed the suffixes `-observation` and `-distractor`. The A/B/C keys were held out, but the suffixes revealed which record was intended as support. This limits what the citation scores say about independent source selection. Each scope also had only two eligible records and a three-item budget, so the design offered no opportunity for top-three displacement once both records entered the candidate pool.

## Verification and replay

The [exact trace](fusion-decisions-trace.json) contains the raw ranked packets, delivered citation packets, exact prompts, stdout and stderr, scoring and artifact hashes. Its SHA-256 is `e01a24d572b70f87ae27fb468e001582b40edb486097ecbb5551d8697688778c`. The hosted [archive recovery](https://github.com/baileyrd/Adaptive-Autonomous-Memory-Subsystem/actions/runs/46198370235) retrieved the existing artifact without rerunning inference and independently emitted that file digest. A separate recount checked all 24 rows against the frozen case keys and raw outputs. It verified scope and cutoff against the case corpus, and checked the exact prompt payload, source actor, locator, producer, timestamps, evidence bytes and digests. No future or foreign citation reached a model. Both arms were fresh on every task. Local format, lint, compilation, 261 unit tests and the MCP acceptance demo passed.

Obtain the pinned b6500 CLI and the Docker GGUF using the [existing artifact commands](shipment-actor-results.md#exact-replay), or use the artifact staging step in the [manual workflow](../../.github/workflows/fusion-decisions.yml). Then run from the repository root.

```sh
export PYTHONPATH=src
export PYTHONHASHSEED=0
python scripts/prepare_static_embedder.py potion-base-8m /tmp/fusion-trial/potion
python scripts/evaluate_fusion_decisions.py \
  --cli /tmp/aams-actor-artifacts/build/bin/llama-cli \
  --model /tmp/aams-actor-artifacts/model.gguf \
  --potion /tmp/fusion-trial/potion \
  --output /tmp/fusion-decisions.json
```

Compare delivered packets, choices and evidence IDs. Runtime timing and process logs vary, so a replay trace need not have the same byte hash. Keep guarded BM25 live and startup recall parked.
