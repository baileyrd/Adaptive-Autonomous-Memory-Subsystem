# Cognitive capabilities after the first held-out evaluation

The architectural objective is useful behavior from accumulated experience. The four experimental arms isolate the effect of enabling each fixed policy on an entire life. Once two policies take different actions they can observe different worlds, so the trial cannot apportion their eventual meal difference to any single retrieval, representation or veto. The [scorecards](scorecards.md) report measured effects, counts and exceptions. The [original matrix](../capabilities.md) gives the wider design evidence and proposed gates.

| Capability | Scope of the evidence in this study | Test that would resolve the remaining question |
|---|---|---|
| Working memory | The controller pairs each sense and action with the delivered outcome. No independent delay manipulation. | Match cue histories and vary distractor count and delay. |
| Episodic memory | Evidence-linked decisions identify the prior meal used and the action taken. The registered return contrast measures the utility of the complete recall policy. | Independently label eligible, relevant and missed episodes at each decision. |
| Long-term retention | Return to A after one fixed B interval measures reuse within a life. | Vary retention delay and B exposure independently. |
| Associative memory | Retrieval uses a fixed meal query. Retrieved episodes can influence action, but retrieval routes are never randomized. | Compare lexical, spatial and learned associations on identical histories. |
| Consolidation | Neither sleep frequency nor immutable writes establish consolidation. | Randomize governed summaries versus raw episodes and grade exception retention. |
| Experience-based learning | Experienced/fresh twins and the write-only placebo support a behavioral test of the fixed recall policy. Per-seed improvements and regressions quantify heterogeneity. | Replicate any revised policy on a new preregistered seed block. |
| Pattern recognition | A meal-bearing coordinate is evidence of a prior event. The run does not score induction of a recurring pattern. | Test novel layouts with genuine patterns and matched decoys. |
| Knowledge abstraction | No concept or general rule is proposed and independently validated within these lives. | Train with counterexamples and test governed rules on unseen tasks. |
| Generalization | Moved food and intervening B change the setting within the same task family. | Hold out complete task families. |
| Transfer learning | Positive and negative changes in experienced versus fresh performance are visible at seed level. | Equalize history and vary relocation or context only. |
| Context recognition | Provenance distinguishes training, interference and evaluation episodes for the observer. It supplies no target context label to the agent. | Score inferred home/stranger identity using independent labels. |
| Contradiction resolution | Revision can veto a recalled coordinate using past evidence. A veto count demonstrates policy activity. Its incremental whole-life effect is measured against recall. | Score veto precision on obsolete, regrown and still-valid targets. |
| Unlearning | A veto suppresses a choice while the episode remains auditable. | Test selective reversal and reinstatement across multiple corrections. |
| Catastrophic forgetting | Return performance combines retrieval, interference and exploration. | Add A-only and time-matched irrelevant-B controls with an A noninferiority threshold. |
| Memory interference | Training and B-source counts reveal competing evidence across phases. A B source alone does not prove a harmful choice. | Manipulate coordinate overlap while holding exposure constant. |
| Confidence and uncertainty | The paired intervals describe variation across world seeds. The study elicits no calibrated confidence from the agent. | Add predictions and abstentions, then measure calibration and coverage. |
| Autonomous knowledge gaps | No experimental arm asks for new evidence on its own initiative. | Introduce costed information requests and grade downstream value. |
| Persistence across restart | Evidence bundles preserve individual SQLite stores and independent-life launch receipts. No same-life crash/resume intervention. | Compare interrupted and uninterrupted decisions with the same checkpoint. |
| Neural adaptation | Controller and representation are frozen. No weight update or learned policy comparison. | Compare a pinned learned route with the fixed policy on fresh families and seeds. |

## What these measurements establish

| Architectural question | Held-out observation | Inference |
|---|---|---|
| Can writing alone change behavior? | Full disabled and record-only trajectories matched across both scenarios. | The observed recall effects require something beyond writing to the store. |
| Can experience guide an action? | On return to A, 17,726 selections of training episodes changed 11,642 fallback actions. The primary gain was +8.3% with a 90% interval from +1.1% to +16.1%. | The controller uses prior experience. Its ability to deliver the registered minimum gain remains inconclusive. |
| Can old meal memories hurt? | After relocation, recall reduced the paired meal ratio by 20.3%. Of 12,510 visible selected targets, 12,464 had no food at decision time. | Negative transfer is measurable at policy level. Current target occupancy is a plausible explanation for individual errors. |
| Does revision mitigate the loss? | Revision improved the moved-food ratio by 25.5% versus recall. It vetoed 75,485 candidates and made zero memory-directed selections in experienced evaluation windows. | Suppressing pursuit restored fallback performance. These observations provide no positive evidence of learning the new locations. |
| Does B interfere with return to A? | B supplied 4,734 of recall’s 17,726 selections on return. Both improvements and regressions occurred across worlds. | Cross-context retrieval is directly visible. Its causal contribution needs a matched interference control. |

## Architectural gaps and order of experiments

1. **Disentangle history from environmental change.** Add a no-relocation twin and an identical-history decision probe. Manipulate only the relocation or memory decision under study. This separates stale knowledge from exploration differences and regrowth.
2. **Separate retrieval from representation and context.** On the same histories, independently label relevant candidates, target occupancy, age, source phase, and whether the target is reachable. Score candidate retrieval separately from selection and chosen action. The current relative-coordinate representation permits different layouts to share an offset. A missing meal from the current view cannot establish that the source episode was false.
3. **Test the controller and revision policy.** Hold candidate lists fixed and compare direct pursuit, the accepted fallback, and evidence-sensitive vetoes. Include food depletion followed by regrowth. Measure missed useful candidates as well as avoided obsolete ones.
4. **Measure retention and interference separately.** Cross delay with B similarity, including A-only and irrelevant-B controls. Measure early and late return behavior with a preregistered curve statistic and account for censored first meals.
5. **Evaluate learned alternatives on fresh tasks.** Compare associative or neural retrieval, governed abstraction and adaptation against the fixed controller after independent development. Freeze the authorization rules, priors and candidate models before new test data. Judge behavioral utility, provenance and cost separately.

These are hypotheses for future experiments. The current trial can attribute a closed-loop effect to an enabled policy, but does not identify which proposed architectural change would improve it.
