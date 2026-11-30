# Behavioral scorecards

## Registered and descriptive contrasts

Counts use raw changes in meals between arms. Intervals are nominal paired 90% intervals on the registered log scale. Only recall versus disabled on return is an acceptance endpoint.

| Scenario | Contrast | Gain (90% interval) | Mean raw meal difference | Better / tied / worse seeds |
|---|---|---:|---:|---:|
| A/B/A return | recall vs disabled | +8.3% (+1.1%, +16.1%) | +0.25 | 32 / 144 / 24 |
| A/B/A return | revision vs recall | -6.6% (-13.1%, +0.4%) | -0.20 | 25 / 143 / 32 |
| Moved food | recall vs disabled | -20.3% (-26.9%, -13.2%) | -1.12 | 7 / 141 / 52 |
| Moved food | revision vs recall | +25.5% (+15.2%, +36.8%) | +1.12 | 52 / 141 / 7 |

## Phase outcomes

Cells show experienced / fresh. Means cover 200 seeds; counts are totals. Restricted latency caps time to first meal at 256 actions, including censored windows. Energy is mean observed energy, not cumulative expenditure.

| Scenario | Arm | Mean meals | Restricted mean latency | Censored | Mean energy | Sleeps | Hurts | Bumps |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| A/B/A return | Disabled | 5.62 / 5.62 | 108.1 / 108.1 | 77 / 77 | 31.9 / 31.9 | 1470 / 1470 | 0 / 0 | 0 / 0 |
| A/B/A return | Record only | 5.62 / 5.62 | 108.1 / 108.1 | 77 / 77 | 31.9 / 31.9 | 1470 / 1470 | 0 / 0 | 0 / 0 |
| A/B/A return | Recall | 6.13 / 5.88 | 100.5 / 108.3 | 72 / 77 | 31.1 / 31.0 | 1398 / 1419 | 0 / 0 | 0 / 0 |
| A/B/A return | Recall + revision | 5.67 / 5.62 | 107.0 / 108.1 | 76 / 77 | 31.9 / 31.9 | 1465 / 1470 | 0 / 0 | 0 / 0 |
| Moved food | Disabled | 5.92 / 5.92 | 103.5 / 103.5 | 76 / 76 | 31.4 / 31.4 | 1419 / 1419 | 0 / 0 | 0 / 0 |
| Moved food | Record only | 5.92 / 5.92 | 103.5 / 103.5 | 76 / 76 | 31.4 / 31.4 | 1419 / 1419 | 0 / 0 | 0 / 0 |
| Moved food | Recall | 4.58 / 5.70 | 128.4 / 103.2 | 97 / 76 | 30.6 / 30.9 | 1543 / 1435 | 0 / 0 | 0 / 0 |
| Moved food | Recall + revision | 5.92 / 5.92 | 103.5 / 103.5 | 76 / 76 | 31.4 / 31.4 | 1419 / 1419 | 0 / 0 | 0 / 0 |

## Memory use in experienced evaluation windows

A selection can reproduce the fallback action. A veto counts a rejected candidate and there can be several per action. Visible target checks use only the agent’s current 3×3 view. Repeated adverse signatures match wake-relative position, action and observed adverse event within an evaluation window.

| Scenario | Arm | Selections | Changed actions | Training sources | B sources | Vetoes | Visible without food / visible | Repeated adverse signatures |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| A/B/A return | Recall | 17726 | 11642 | 17726 | 4734 | 0 | 11007 / 11111 | 0 |
| A/B/A return | Recall + revision | 88 | 65 | 88 | 88 | 77640 | 0 / 0 | 0 |
| Moved food | Recall | 18328 | 12327 | 13652 | 0 | 0 | 12464 / 12510 | 0 |
| Moved food | Recall + revision | 0 | 0 | 0 | 0 | 75485 | 0 / 0 | 0 |

## Evidence-linked cases

The frozen rule selects the lowest seed ID with each sign of D in each scenario. Complete source observations, chosen and fallback actions, subsequent outcomes and pair-level counts are in [cases.json](cases.json).

- **A/B/A return, positive, seed 10004.** Recall meals were [17, 15] and disabled meals were [9, 9], in experienced/fresh order. At life action 515, the controller cited ev-step-000002 at offset (-1, 0), moved East instead of South, and observed Moved.
- **A/B/A return, negative, seed 10002.** Recall meals were [11, 15] and disabled meals were [14, 14], in experienced/fresh order. At life action 513, the controller cited ev-step-000005 at offset (1, 1), moved East instead of South, and observed Moved.
- **Moved food, positive, seed 10007.** Recall meals were [16, 7] and disabled meals were [12, 12], in experienced/fresh order. At life action 257, the controller cited ev-step-000007 at offset (0, 4), moved East instead of South, and observed Moved.
- **Moved food, negative, seed 10001.** Recall meals were [0, 1] and disabled meals were [1, 1], in experienced/fresh order. At life action 258, the controller cited ev-step-000010 at offset (3, 2), moved North instead of South, and observed Moved.

## Resource diagnostics

Concurrent captures on Linux. CPU utilization is cumulative child CPU divided by elapsed time; 100% equals one full core. RSS is peak child high-water memory, not summed concurrent memory. Disk growth is the logical size of files created in an initially empty destination.

| Capture | Elapsed h | CPU h | CPU utilization | Peak RSS MiB | Storage growth GiB |
|---|---:|---:|---:|---:|---:|
| formal-primary | 2.31 | 1.86 | 80.8% | 19.4 | 2.04 |
| formal-replay | 2.31 | 1.86 | 80.8% | 19.4 | 2.04 |

The registered evaluator took 2.1 minutes. [Resource measurements](resources.json).
