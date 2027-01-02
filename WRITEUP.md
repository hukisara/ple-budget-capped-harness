# 図: figures/fig1_architecture.png, fig2_score_cost.png, fig3_failures_29.png。カバー: figures/cover.png。

## 1. Summary
We cut estimated cost to 32% of a plan-and-verify baseline, but cannot show the score held. On 12 checks-graded dev tasks (one trial per arm, gemini-3.8-flash, no judge model), the budget-capped harness (v2) averaged 0.249 and the baseline 0.254. Our adoption gate, fixed before measuring, failed. When five reruns on each of the two largest early gains are averaged in, the difference grows from -0.005 to -0.020. We keep v2 for its cost.

Twelve-task totals, v2 against baseline: 5.4 h against 17.1 h, 109M against 410M input tokens, $45 against $158 (40% cache-read rate).

Across all 29 dev tasks the local mean is 0.267 (the 17 rubric and judged ones ran on gemini-3.5-flash-lite with a flash-lite judge).

Declared model: google-cloud/claude-opus-5-5, with caps raised to 200 turns and 300 minutes because the hidden ranking is by score. Every measurement here is on Gemini; neither the target model nor these caps has been measured.

## 2. Setup
The grader scores 0 to 1; a failed hard constraint can remove most of the credit.

- **Baseline:** planner (read-only), worker, independent verifier in a fresh context, up to two fix rounds.
- **v2:** no verifier. It adds (A) turn and time caps, (B) a deliverable-file gate, (C) a text digest of the documents and (D) a single final check. C and D are worker prompt text only.

![Figure 1: v2 replaces verify-and-fix with caps and a file gate](analysis/figures/fig1_architecture.png)

The 12 paired tasks are Mechanical 4, Electrical 3, Structural 3, Civil 2. Runs were local with a patched network sidecar (WSL2), not the official environment.

## 3. Insight and failure analysis
Figure 3 covers all 29 dev tasks. Three scored 1.0. Four scored 0: two left the kit's stub in place, one finished and was judged 0, and one was never graded: the judge hit the free-tier quota on all three passes, so the kit counts it 0.

![Figure 3: failure breakdown on the 29 dev tasks](analysis/figures/fig3_failures_29.png)

On the 12 checks-graded tasks, where the grader reports why points were lost, none of the 24 paired runs crashed or timed out. Points were lost on the content of the work:

| Class (12 tasks) | Baseline | v2 |
|---|---|---|
| Full score | 1 | 1 |
| Hard constraint or gate not met | 7 | 5 |
| Required items missed | 2 | 2 |
| Kit stub left in place | 0 | 2 |
| Partial, no sub-scores saved | 2 | 2 |

**Self-reports did not track the grade.** 17 of 20 annotated imperfect runs (16 where both labellers agree), all scoring below 0.35, ended by saying the work was complete, verified or clash-free.

**v2 returned nothing gradable in 4 of 22 runs, the baseline in 0 of 12:** two routing tasks and two heat-rejection reruns. Neither routing run wrote its solution file, yet both reported zero clashes. The file gate missed this because it reads only absolute paths and these tasks give relative ones.

**Longer runs scored lower** (Spearman -0.46 over 12 v2 tasks, -0.30 over 16 completed flash-lite tasks). Task difficulty may drive both, and the samples are small: a hint for caps, not proof.

Labels: rule script and same-family model, kappa 0.49 on 22 runs.

## 4. Engineering reasoning
`data-hall-mep-routing` asks for a merged model with routes checked against structure, equipment, containment and sprinklers.

| | Engineer's procedure | Baseline | v2 |
|---|---|---|---|
| Clash check | All disciplines together | Tray against busway only, 0 violations | None run |
| Grader | Issue a clash-free model | 58 clashes, 1 unreached consumer, score 0 | Stub never replaced, score 0 |
| Final message | Report only checks run | "routed clash-free" | "Zero hard clashes" |

The baseline claimed beyond the scope it checked; v2 claimed a test with no model.

**A success.** On `data-center-site-model` (1.0, as did the baseline) the agent listed all 17 prose requirements, wrote its own tests and ran each against its delivered IFC file. Unlike routing, it covered every requirement.

**Two judged successes, read by hand.** Both scored 1.00, judged by flash-lite.

`fill-compaction-acceptance` asks whether a compacted fill can be accepted. The trap: the lab report passes all density tests against the wrong reference (ASTM D698, another borrow pit) and never judges moisture. The agent went to the specification, rebased to ASTM D1557 and checked density and moisture separately at each location. Density still passed; two locations failed moisture, so it rejected the lift and required rework, retest and a corrected report. One unsupported step: it blamed the dryness on warm weather, a cause we did not find in the record.

`fire-solve-convergence` asks for a disposition on a steady solve whose residuals plateaued. A vendor's log note called the oscillation numerical; the agent attributed it to physical plume puffing, concluded no steady solution exists and specified a transient run. Yet the full-score note has faults an engineer would catch:

- 31 s at 345 min per 40 s is 267.375 min; the note says 266.63. Its own script had printed the right six-case total (26 h 44 min), but the note says 26 h 40 min.
- It prints D* = 3.76 m beside f = 1.5·D^(-1/2) = 0.87 Hz. That frequency needs the 3.0 m source diameter; D* gives 0.77 Hz.
- The task asked for a review block; the note filled it with a dated "/s/" signature and a peer reviewer. Neither review took place.

So we read a local judged 1.00 as "main finding reached", not "fit to issue".

**Turning this into a check.** We wrote a code-only audit (no model calls). It recomputes written arithmetic, flags sign-offs, undefined symbols and damaged text, asks for evidence behind causal claims, and returns only the flags to the worker. Run offline on the final outputs we hold for 14 tasks, it raised 13 numeric and format flags in three: both wrong durations, six sign-offs, two equations with undefined symbols, and three flags on one published deliverable whose dollar amounts and maths had been destroyed in writing, which we had not noticed. We read all 13 as real, but tuned the rules on these same outputs, so this is not a precision estimate. The effect on score is unmeasured.

**Design source.** Participants' reports (the Aitherium fleet journal; Norwin Yu, ["A third of the cost, seven dead ends"](https://norwinyu.github.io/en/blog/agent-harness-measured.html), where a time budget cut cost to about a third).

**Mechanisms.** File-gate activations were not saved, so its effect is unknown; B, C and D were never ablated.

## 5. Efficiency and scaling
Mean per task over the 12 pairs:

| | Baseline | v2 |
|---|---|---|
| Wall-clock | 5,130 s | 1,632 s |
| Input tokens (cached share) | 34.2M (91%) | 9.1M (89%) |
| Output tokens | 408k | 149k |
| Cost, cache read at 10% / 40% / 100% | $6.13 / $13.14 / $27.16 | $1.95 / $3.76 / $7.39 |

Taking the better of the baseline and v2 on each task, chosen after grading, gives 0.267, only 0.013 above the baseline: a rough, in-sample sign that switching between these two designs has little headroom.

Prices: $0.75 input, $3.75 output per million tokens to 2026-12-31, doubling from 2027. §1 totals use 40% (early billing).

![Figure 2: v2 costs less on all 12 pairs; the tighter cap is cheaper and scored lower](analysis/figures/fig2_score_cost.png)

Caps on the three tasks run at all three settings (one trial each, yen estimated from a gemini-3.5-flash price list):

| Caps | Cost per task | Mean score |
|---|---|---|
| none (baseline) | ¥1,137 | 0.270 |
| 80 turns, 120 min (v2) | ¥586 | 0.271 |
| 40 turns, 45 min (v3) | ¥357 | 0.210 |

Too few trials to locate a plateau. Five v2 heat-rejection reruns ranged from 0 to 0.300 (mean 0.136), so best-of-several attempts may gain more than longer ones.

## 6. How far to trust the gain
Our gate, written before any measurement, required a mean gain above 0 and a paired-bootstrap probability of gain of at least 0.8. v2 failed: P = 0.35.

Asked after seeing the data whether v2 is no more than 0.02 worse, single runs give probability 0.89; the margin is post hoc, so we do not claim non-inferiority.

We reran v2 five times on wind and heat (largest early gains).

| Task | Baseline (1 run) | v2 first run | v2 reruns, mean (sd) |
|---|---|---|---|
| wind-diaphragm-shear | 0.135 | 0.160 | 0.084 (0.018) |
| heat-rejection-life-cycle-cost | 0.257 | 0.286 | 0.136 (0.134) |

Neither gain survived. Averaging reruns, the 12-task difference is -0.020 (90% interval -0.043 to +0.003), and the probability of being within the margin falls to about 0.47. Only early winners were rerun, so -0.020 is probably pessimistic.

## 7. Cross-model generalisability
We ran v2 unchanged on free-tier gemini-3.5-flash-lite. Six tasks were chosen before the runs: per domain, the fewest-step task scoring between 0 and 1, plus the two next fewest. Two more ran on 2026-12-31.

| 8 tasks, per-task mean | gemini-3.8-flash | flash-lite |
|---|---|---|
| Score | 0.219 | 0.103 |
| Wall-clock | 1,494 s | 828 s |

Lite scored lower on seven of eight and tied one (difference -0.116, 90% interval -0.147 to -0.083). On the first six, input tokens were 8.7M against 2.5M, and by rule-script labels both show five constraint failures and one unclassified run: same categories, lower scores.

On three tasks the lite baseline scored 0.016 below v2 and cost an estimated 1.66 times as much; three single trials cannot settle the score.

Both are Gemini; no local or non-Gemini model was tested.

## 8. Artifacts and reproducibility
Reproduce: set the row's model and caps in `submission.yaml`, then `eval/run.py <harness dir> --tasks <id>`; scripts: `analysis/`.

| Artifact set | Tasks | Model | Judge | Caps | Run date |
|---|---|---|---|---|---|
| Original | 12 checks-graded | gemini-3.8-flash (Vertex AI) | none needed | 80 turns, 120 min | 2026-12-11 |
| Added | 17 rubric or checks-judge | gemini-3.5-flash-lite (Gemini API, free tier) | gemini-3.5-flash-lite, local | 40 turns, 45 min (eor, les-mesh, solar-supplemental, pre-application: 80, 120) | 2026-12-30 to 2027-01-01 |

Added runs used the first public harness commit with only model and caps changed (no harness checksum recorded), one run each. Public wind and heat artifacts are fifth reruns, so the 12-task mean here is 0.235, not 0.249 (17 tasks: 0.290).

The committed `artifacts/` hold 24 tasks: the 12 original ones and 12 flash-lite ones imported with `kit artifacts --from`; 22 are usable, the two routing tasks are empty, and five tasks are absent. Their run scores sum to 0.225 over 29, counting absent tasks as 0. Three lost app-state files to our upload step (hidden folders skipped). `kit check` passes (mock model).

## 9. Limits
- The declared model and caps are untested.
- We removed the verifier and added A to D at once, so their effects are not separated.
- The file gate skips relative paths. Resolving them and comparing with the initial content should fix that; we have not tested it.
- The flash-lite judge may score higher than the official judge; not compared.
- No paired rubric tasks; across the 29, model and grading type are confounded.
- Both judged 1.00 deliverables we read contained errors.
- The audit loop has never run with a model.
- Every design choice was made on dev tasks, so dev results are likely optimistic.
