# First formal held-out behavioral evaluation

**Registered return criterion: inconclusive.** Across 200 paired world seeds, enabling episodic recall changed the experienced-to-fresh meal ratio by **+8.3% (90% interval +1.1% to +16.1%)** relative to the disabled policy. The registered criterion requires a lower bound of at least +10%, a complete return-recall harness verdict of met, and all mandatory integrity checks. The return-recall harness alone reported **unclear**, with an experienced-to-fresh effect of +8.3% (90% interval +1.1% to +16.1%). These estimands answer different questions.

Each world seed contributed an experienced and a fresh life in each of four configurations and both scenarios. Each phase had 256 actions. This gives 1,600 paired trials, plus 1,600 independently recaptured pairs used only for verification. Each effect uses one copy of the data. No lives were excluded, replaced or retried. Censored first meals remain in the tables.

For each arm the registered score is the log of (experienced meals + 1) / (fresh meals + 1). Within seed, subtract the comparison arm’s score, average across seeds, then exponentiate and subtract one. The nominal paired 90% interval uses variability across seeds. Absolute meal differences answer a separate question. [Registered plan](../plan.md) · [Configuration frozen before collection](https://github.com/baileyrd/Adaptive-Autonomous-Memory-Subsystem/commit/a79f991f9c7f0eaf60dc59492e7792484f5a9270) · [Diagnostic reproduction](preflight-smoke.json).

## Return and environmental change

**A/B/A return.** Recall versus disabled yielded +8.3% (90% interval +1.1% to +16.1%). On the log-score contrast, 32 seeds improved, 144 tied and 24 regressed. Adding revision to recall yielded -6.6% (90% interval -13.1% to +0.4%). Revision contrasts and all moved-food effects are descriptive.
Experienced lives averaged 5.6 / 6.1 / 5.7 meals in disabled / recall / revision order. Restricted time to first meal averaged 108.1 / 100.5 / 107.0 actions, including 77 / 72 / 76 lives censored at action 256. Mean energy was 31.9 / 31.1 / 31.9. Across the experienced lives, sleeps numbered 1470.0 / 1398.0 / 1465.0, hurts 0.0 / 0.0 / 0.0 and collisions 0.0 / 0.0 / 0.0, in the same arm order.

**Moved food.** Recall versus disabled yielded -20.3% (90% interval -26.9% to -13.2%). On the log-score contrast, 7 seeds improved, 141 tied and 52 regressed. Adding revision to recall yielded +25.5% (90% interval +15.2% to +36.8%). Revision contrasts and all moved-food effects are descriptive.
Experienced lives averaged 5.9 / 4.6 / 5.9 meals in disabled / recall / revision order. Restricted time to first meal averaged 103.5 / 128.4 / 103.5 actions, including 76 / 97 / 76 lives censored at action 256. Mean energy was 31.4 / 30.6 / 31.4. Across the experienced lives, sleeps numbered 1419.0 / 1543.0 / 1419.0, hurts 0.0 / 0.0 / 0.0 and collisions 0.0 / 0.0 / 0.0, in the same arm order.

![Cumulative distribution of experienced meals in each configuration](meal-distributions.png)
![Seed-level gains and regressions for recall and revision](paired-effects.png)

## What retrieved memories changed

On return to A, recall selected a prior meal 17,726 times in experienced evaluation windows and changed 11,642 actions relative to the fixed fallback. Of selections, 17,726 cited training episodes and 4,734 cited intervening B episodes. A selected target was visible with no food on 11,007 of 11,111 visible-target selections. The revision arm vetoed 77,640 candidates and still changed 65 actions. Repeated adverse position/action/event signatures numbered 0 under recall and 0 under revision.
A meal occurred within the next eight actions after 18.4% (2,068/11,257) of eligible changed recall decisions and 17.1% (6,565/38,343) of the other decisions. Windows overlap and begin in different states. Their rates describe subsequent behavior. A causal effect of choosing that action would require an identical-history intervention.

After food moved, recall selected a prior meal 18,328 times in experienced evaluation windows and changed 12,327 actions relative to the fixed fallback. Of selections, 13,652 cited training episodes and 0 cited intervening B episodes. A selected target was visible with no food on 12,464 of 12,510 visible-target selections. The revision arm vetoed 75,485 candidates and still changed 0 actions. Repeated adverse position/action/event signatures numbered 0 under recall and 0 under revision.
A meal occurred within the next eight actions after 12.7% (1,514/11,928) of eligible changed recall decisions and 13.1% (4,918/37,672) of the other decisions. Windows overlap and begin in different states. Their rates describe subsequent behavior. A causal effect of choosing that action would require an identical-history intervention.

On A/B/A return the recall estimate was positive, and its uncertainty interval includes effects on both sides of the registered +10% threshold. The experiment therefore leaves the required benefit unresolved. After relocation, recall produced fewer meals, a longer wait to first meal, more censored lives and more sleeps. Revision removed the measured post-change loss while producing zero memory-directed selections in the experienced moved-food window. The observed mechanism was suppression of pursuit and reversion to fallback. The study gives no evidence that revision learned a new food location. On return to A it also largely suppressed memory direction, and the revision-versus-recall interval includes zero.

The enabled controller queries up to four lexical matches for a prior meal, pursues a body-relative offset and can veto candidates last observed empty underfoot. Many selected targets in view were currently empty. Such pursuit can waste steps without a collision or an empty eating action. No experienced arm recorded a hazard or collision; the repeated-adverse-event measure therefore has little power to detect wasted movement. Local visibility and candidate eligibility make the next-eight-action comparison particularly susceptible to selection effects.

The traces establish that authorized earlier meals were retrieved and sometimes applied. A selected offset may have lost food, regrown it, or referred to another layout. Current visibility diagnoses only a subset of selections. A B citation indicates possible context interference. Calibrating retrieval relevance, context recognition or veto accuracy requires independent time-resolved labels. [Evidence-linked positive and negative cases](scorecards.md#evidence-linked-cases) · [Source observations and decisions](cases.json).

![Meal within eight actions by decision type](decision-outcomes.png)
![Mean cumulative meals during experienced and fresh phases](meal-trajectories.png)

The trajectories describe the timing of meals during the fixed evaluation window. A/B/A has one delay and one intervening environment. Moved food has no matched unchanged-history arm. Neither scenario independently measures a relearning rate or resistance to catastrophic forgetting.

## Integrity and terminal reconstruction

The evaluator matched disabled and record-only complete trajectories for all 200 seeds in each scenario, verified fresh store isolation, checked authorized prior citations, and matched the independent replay in all eight arm/scenario combinations. Across both captures the evaluator reconstructed 4,392 terminal outcomes among 6,400 lives. An independent check derived action consequences from the sensed neighborhood, energy and chosen action. It matched 2,862,808 delivered outcomes and the phase counters for 11,200 phases, including meals, hurts, bumps, sleeps and mean energy. These checks validate simulator scoring. A missing final wire observation leaves the final durable write unproven. [Evaluator and paired rows](evaluator.json) · [Independent physics check](physics-check.json).

Original wire logs, SQLite stores and sidecars, launch receipts, both harness reports and the exact executable are available in the [immutable evidence archive](https://github.com/baileyrd/Adaptive-Autonomous-Memory-Subsystem/tree/9dadc632a84575faf548e5cc64c4cc082c30b37f). Archive extraction and independent re-analysis reproduced 26 measured output files byte for byte. [Re-analysis record](reanalysis.json) · [Reproduction steps](reproduce.md).

## Research materials

- [Behavioral and resource scorecards](scorecards.md), including experienced and fresh values for every arm and scenario.
- [Updated cognitive capability matrix, architectural gaps, and prioritized experiments](capabilities.md).
- [Raw per-seed simulator outputs from both captures](raw), [per-phase observations](phase-metrics.csv), [per-life decision measures](decision-metrics.csv), [mean meal trajectories](meal-curves.csv) and [arm summaries](summaries.csv).
- [Timing, CPU, peak process RSS and storage](resources.json). Resource measurements describe this implementation and host.
- [Tracking issue #161](https://github.com/baileyrd/Adaptive-Autonomous-Memory-Subsystem/issues/161) and [accepted integration #160](https://github.com/baileyrd/Adaptive-Autonomous-Memory-Subsystem/pull/160).
