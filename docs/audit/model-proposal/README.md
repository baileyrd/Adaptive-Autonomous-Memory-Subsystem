# One offline model-authored pacing proposal (#126)

**Inconclusive for later decisions.** Qwen2.5 3B Instruct supplied the additional condition `drain < items` on its first and only attempt. Its structured citations named `prior-a` and `prior-b` and omitted `label-printing-5`. The scripted reviewer applied the frozen citation requirement and rejected the pending candidate. Zero of six frozen pairs were executed. Downstream drops, elapsed ticks, missed deadlines, ties and regressions are all **unmeasured**.

The explanation referred to “the third observation” and incorrectly said pacing could lead to fewer ticks there. The archived counterexample actually recorded three ticks paced and two direct, both lossless. The formal rejection was for the omitted evidence ID. The experiment cannot distinguish a rule that would transfer from one that would fail.

## Freeze and isolation

Main was `e9598b9da1463e32730cfcecf5122b2ace84fedf`. Before inference, commit `117248e2f377ac9d0c7afcd6ac12414e54078baa` froze the [six configurations and protocol](protocol.json), [exact input](input.txt), and [settings and weight digest](settings.json). The duplicate check compared full input tuples with the 20 original test rows, both supporting observations and all six developer-revision rows. The baseline was the original approved pacing lesson. The objective, tied winners, per-pair regression reporting, review checks and stop conditions were fixed before the call.

The proposer was a fresh CPU llama.cpp text completion using the verified Q4_K_M weights from the Docker Model Catalog. The inference process ran outside the checkout with a cleared environment and isolated Python imports. Its working directory initially contained only the invocation and prompt. Only the explicitly tokenized UTF-8 prompt entered the model context. The model had no tools, filesystem interface, conversation history, retrieval or network interface. The evaluator authored the evidence packet and general rule grammar. It included no revised rule, derived solution field, held-out input or answer key. This was input isolation for a tool-free local model. The inference process used the host filesystem to load its runtime and weights.

The [one-shot invocation](generate.py) used no system message, no added BOS, greedy sampling and one completion. The [native response envelope](completion.json) records 666 prompt tokens, 102 completion tokens and a normal stop. [response.txt](response.txt) contains the returned text verbatim, including its original end of file.

## Lineage and replay

The offline replay reconstructs the original approved parent and supporting experiences, imports the archived counterexample as separate scoped evidence, and files the proposal with exactly the model's two citations. It encodes the model's comparison as `drain - items < 0` in the original conjunction. The claim preserves the parent ID, original comparison, derived measurement and raw-response digest. The model receives no credit for the evaluator's translation. The reviewer `model-trial-fixture-reviewer` persisted the proposed-to-rejected transition using the native candidate API. Reopening SQLite verifies the rejection, the approval gate, and continued access to the original parent. No human added a citation or repaired the proposal.

From the repository root, ordinary replay uses the recorded completion and requires no model package, weights or network.

```sh
PYTHONPATH=src python scripts/replay_model_proposal.py > /tmp/aams-model-proposal.json
cmp /tmp/aams-model-proposal.json docs/audit/model-proposal/trace.json
```

Trace SHA-256: `ca0f981c3481fc8e0b201172d848da023ec357f6dce6b47bf68b235150e15437`. Open the [standalone viewer](../AAMS-Memory-in-Motion.html#model) and select **Model proposal**. Its three stages show the exact evidence prompt, the verbatim first response and the recorded rejection.
