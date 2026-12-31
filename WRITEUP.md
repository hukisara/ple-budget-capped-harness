# A third of the cost for a 0.005 to 0.021 lower score on 12 dev tasks: a budget-capped plan-and-work harness (gemini-3.8-flash)


## 1. Summary
On 12 public dev tasks graded by checks (one trial per task, gemini-3.8-flash, no judge model involved), a budget-capped harness (v2) scored 0.249 against 0.254 for a plan-and-verify baseline. The paired mean difference is -0.005 (paired-bootstrap P(gain) = 0.35, the share of resampled task sets in which v2 wins; the pre-set adoption gate was 0.8). v2 used 32% of the estimated cost, 32% of the wall-clock time and 27% of the input tokens.

The two tasks where v2 first looked better did not hold up in five reruns each. Re-averaging them moves the 12-task difference to -0.021. The 14 rubric tasks, the 3 judge tasks and any second model were not measured. At our token volume v2 costs $1.95 to $7.39 per task at the official price. Only the most favourable cache rate is below the $2.50 zero-point of the cost score, and none is below the $1.50 Stage 2 cap.

Declared model: google-cloud/claude-opus-5-5 with caps of 200 turns and 300 minutes (neither measured; every number here is on Gemini). Repository: this one; the commit SHA is listed in Project Links on the Kaggle Writeup.

## 2. The task, the arms and the setup
A dev task gives a project folder (drawings, specifications, spreadsheets) and asks for deliverables, for example an IFC building model whose pipes and trays must not collide with racks, columns and sprinkler heads. A grader scores the files from 0 to 1. A "checks" task is scored by code only. Hard constraints cap the score, so one violated gate removes most of the credit.

- **Baseline:** planner (read-only), worker, then an independent verifier in a fresh context with up to two fix rounds.
- **v2:** the verifier is removed and four mechanisms are added: a turn and time budget (A), a deliverable-file gate (B), a one-off text digest of the documents (C) and one final check (D).
- Both arms share the kit's agent loop; v2 adds prompt text for C and D. Figure 1 maps each box to code.

![Figure 1: v2 adds a budget, a file gate, a document digest and one final check; the verifier and fix rounds exist only in the baseline](analysis/figures/fig1_architecture.png)

Measurement: 12 checks-graded tasks (Mechanical 4, Electrical 3, Structural 3, Civil 2), one trial per task and arm. Scores come from the kit's graders run locally. The local run patched the kit's network-policy sidecar (the WSL2 kernel lacks a firewall module), so it is not the official environment. Cost is token counts times a stand-in price list. Billing came to 1.16 times the estimate.

## 3. Failure analysis
Figure 3 classifies the 24 runs. No run crashed or timed out. Two v2 runs ended with the kit's submission stub still in place.

![Figure 3: points were lost to violated constraints and missed items; 17 of 20 annotated imperfect final messages still claimed completion](analysis/figures/fig3_failures.png)

| Class | Baseline | v2 | Example |
|---|---|---|---|
| Full score | 1 | 1 | data-center-site-model |
| Hard constraint or gate not met | 7 | 5 | wind-diaphragm-shear: design infeasible in some load scenarios |
| Required items missed | 2 | 2 | mv-conveyance-study: hard-item recall 0.39 baseline, 0.08 v2 |
| Kit stub left in place (valid = 0) | 0 | 2 | data-hall-mep-routing and its -offset variant |
| Partial score, no sub-scores saved | 2 | 2 | data-hall-device-takeoff, frame-extension-method |

1. **Self-reports are unreliable.** Of the 20 annotated imperfect runs, 17 end with a message saying the work is complete, verified or clash-free. The graders scored all 20 below 0.35.
2. **v2 left the stub in place twice.** Both are routing tasks, and the grader reports "submission stub was never replaced". Neither agent made a write call; each only opened the stub. Both runs stopped at exactly 161 steps, which matches the 80-turn cap applied to planner and worker, but cap hits were not logged, so that cause is a hypothesis. The file gate checks existence and size only, so it passed the stub. The baseline's files parsed and failed on clashes.

Annotation: annotator A is a rule script over grader fields; annotator B is the same model family reading each run's grader summary and final message, so B is not independent of the model under test. On 22 annotated runs the agreement is 73% (Cohen's kappa 0.49, agreement beyond chance) on the five-way label and 82% (kappa 0.61) when the two "file/gate" labels are merged. The claim-of-completion flag agrees on 90% (kappa 0.61). The two frame-extension-method runs have no saved sub-scores and were not annotated. Scripts: `failure_annotate_A.py`, `annotator_agreement.py`.

## 4. Engineering reasoning: one task against the engineer's procedure
A licensed engineer's workflow ends with a check of the whole model before issue. Task `data-hall-mep-routing` describes the BIM coordinator's job, which includes clash-checking the routes against the other disciplines the rebuilt room (racks, columns, CRAHs, PDUs, containment, sprinkler heads).

| Step | Engineer's procedure (from the task statement) | Baseline trace (483 steps) | v2 trace (161 steps) |
|---|---|---|---|
| Check scope | Clash test against all discipline models combined | One custom check, tray vs busway only: 13 trays x 22 busways, "Violations: 0" (step 468) | No clash check run |
| Result | Issue only a clash-free model | Grader: 58 clashes (violation rate 0.069) and one unreached consumer; gates 1 and 2 failed, score 0 | Grader: submission stub never replaced, score 0 |
| Final message | State what was verified | "routed clash-free, code-compliant, fully connected" | Describes files; cites no verification |

The baseline verified within a scope it chose itself, and its claim covered more than that check. Mechanism D asks for one check against the requirement checklist for this reason. In this task v2 ran no clash check either, so D did not close this gap.

Where each mechanism came from, and what was measured:
- **A (budget):** the first baseline run on one task used 124 model calls and 7.0M input tokens before a billing cap stopped it. Completed baseline runs averaged 34M input tokens per task against 9M for v2.
- **B (file gate):** a missing file scores zero. The gate passed two stub files (section 3), and its mid-run activations were not logged, so its effect is unmeasured.
- **C (digest) and D (final check):** not ablated individually. Their effect is unknown; only the bundle was measured.

We grepped the harness for the 29 dev task ids and for grader and test paths: 0 hits in our code (one comment in the kit's `taskbridge.py` mentions graders).

## 5. Efficiency
Per task, over the 12 pairs (mean):

| | Baseline | v2 |
|---|---|---|
| Wall-clock | 5,130 s | 1,632 s |
| Input tokens (cached share) | 34.2M (91%) | 9.1M (89%) |
| Output tokens | 408k | 149k |
| Official price, cache read at 10% / 40% / 100% of input | $6.13 / $13.14 / $27.16 | $1.95 / $3.76 / $7.39 |

Price used: $0.75 input, $3.75 output per million tokens (to 2026-12-31). The 40% column is the cache-read rate that reproduces the billed total. The official cost score is 0% above $2.50 per task and Stage 2 caps spending at $1.50 per task, so v2 is under $2.50 only with the most favourable cache assumption and above $1.50 in every case.

![Figure 2: v2 lies left of the baseline on 12 of 12 pairs at similar scores; the 40-turn variant is cheaper again but scores lower](analysis/figures/fig2_score_cost.png)

Budget sweep on the three tasks run under all three settings (one trial each):

| Caps | Cost per task (yen, est.) | Mean score |
|---|---|---|
| none (baseline) | 1,137 | 0.270 |
| 80 turns, 120 min (v2) | 586 | 0.271 |
| 40 turns, 45 min (v3) | 357 | 0.210 |

Score is flat from no cap to the v2 cap and drops at the tighter cap, so the plateau ends near v2. Three tasks and one trial each cannot confirm that.

## 6. Reliability of the gains
Adoption gate (set in the project rules before any measurement): mean gain above 0 and P(gain) of at least 0.8. v2 fails it (P = 0.35). The 0.02 non-inferiority margin was chosen after seeing the data, so it is a post-hoc reading; within that margin, v2 holds with probability 0.89 on single runs.

| Task | Baseline (1 run) | v2 first run | v2, five reruns (mean, sd) |
|---|---|---|---|
| wind-diaphragm-shear | 0.135 | 0.160 | 0.084, 0.018 |
| heat-rejection-life-cycle-cost | 0.257 | 0.286 | 0.136, 0.134 |

Both tasks were picked because v2 looked best on them, so the first run was biased upward. With reruns averaged in, the 12-task mean difference is -0.021 and P(within 0.02) falls to 0.46. Our best estimate of the mean difference is between -0.021 and -0.005. The baseline was run once per task, so its own spread is unknown. v2 produced a score of 0.000 in two of the five heat reruns.

## 7. Models
On six checks-graded tasks, gemini-3.5-flash-lite scored 0.093 against 0.231 for gemini-3.8-flash with v2 (lower on all six). Both are one model family; the declared target model is untested.

## 8. Reproducibility
To reproduce a row: `kit check`, then `eval/run.py` on the harness directory with `--tasks <id>` . The harness is at the repository root; per-run tables are in `analysis/results/`; figure and statistics scripts are in `analysis/`. Differences from the official environment: patched network-policy sidecar, local judge setup (unused here), price-based cost. The `kit check` result on the final commit and the state of `artifacts/` (10 of 29 dev tasks usable, 2 empty, 17 not committed) are given in the Kaggle Writeup and in the root README.

## 9. What did not work, and limits
- The independent verifier: removing it together with adding A to D cut cost by 68%; the score change was not resolvable, and the two changes were not separated.
- Reruns erased the two apparent gains (section 6).
- v3 cut cost a further 39% against v2 and lost 0.06 on three tasks (n = 3, one trial each).
- Not measured: 14 rubric tasks, 3 judge tasks, a second model, baseline variance, effects of mechanisms B, C and D alone, hidden-set behaviour. Dev results are optimistic for the hidden 56 tasks because every design choice was made on dev.

---
