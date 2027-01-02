# One-third the cost, score parity not shown: a budget-capped harness for PLE

## 1. Summary
We cut estimated cost to 32% of a plan-and-verify baseline, but cannot show the score held. On 12 checks-graded dev tasks (one trial per arm, gemini-3.8-flash, no judge model), the budget-capped harness (v2) averaged 0.249 and the baseline 0.254. Our adoption gate, fixed before measuring, failed. When five reruns on each of the two largest early gains are averaged in, the difference grows from -0.005 to -0.020. We keep v2 for its cost.

Twelve-task totals, v2 against baseline: 5.4 h against 17.1 h, 109M against 410M input tokens, $45 against $158 (40% cache-read rate).

Across all 29 dev tasks the local mean is 0.301 (the 17 rubric and judged ones ran on gemini-3.5-flash-lite with a flash-lite judge).

Declared model: google-cloud/claude-opus-5-5, with caps raised to 200 turns and 300 minutes because the hidden ranking is by score. Every measurement here is on Gemini; neither the target model nor these caps has been measured.

## 2. Setup
Scores run 0 to 1; a failed hard constraint can remove most of the credit.

- **Baseline:** planner (read-only), worker, independent verifier in a fresh context, up to two fix rounds.
- **v2:** no verifier. It adds (A) turn and time caps, (B) a deliverable-file gate, (C) a text digest of the documents and (D) a single final check. C and D are worker prompt text only.

![Figure 1: v2 replaces verify-and-fix with caps and a file gate](analysis/figures/fig1_architecture.png)

Pairs: Mechanical 4, Electrical 3, Structural 3, Civil 2; local WSL2 runs with a patched network sidecar, not the official environment.

## 3. Insight and failure analysis
Across all 29 dev tasks (Figure 3), four scored 1.0. Three scored 0: two left the kit's stub in place and one finished and was judged 0.

![Figure 3: failure breakdown on the 29 dev tasks](analysis/figures/fig3_failures_29.png)

On the 12 checks-graded tasks, none of the 24 paired runs crashed or timed out; points were lost on content:

| Class (12 tasks) | Baseline | v2 |
|---|---|---|
| Full score | 1 | 1 |
| Hard constraint or gate not met | 7 | 5 |
| Required items missed | 2 | 2 |
| Kit stub left in place | 0 | 2 |
| Partial, no sub-scores saved | 2 | 2 |

**Self-reports did not track the grade.** 17 of 20 annotated imperfect runs (16 where both labellers agree), all below 0.35, ended claiming complete, verified or clash-free work.

**v2 returned nothing gradable in 4 of 22 runs, the baseline in 0 of 12:** two routing tasks and two heat-rejection reruns. Neither routing run wrote its solution file, yet both reported zero clashes. The file gate reads only absolute paths and missed these relative ones.

**Longer runs scored lower** (Spearman -0.46 over 12 v2 tasks, -0.25 over 17 completed flash-lite tasks). Difficulty may drive both: a hint for caps, not proof.

Labels: rule script and same-family model, kappa 0.49 on 22 runs.

**Zeros we tried to close** (flash-lite, 80 turns, 120 min; nothing adopted). A mid-run write reminder left `data-hall-mep-routing` at 0.000 (one valid run). A coverage checklist left `solar-supplemental-review` at 0.000 (two runs per arm); missing check items are confirmed, but not what zeroed it. On 2027-01-02 both produced files on the submitted code and scored 0.000 again; we did not inspect them.

## 4. Engineering reasoning
`data-hall-mep-routing` asks for a merged model with routes checked against structure, equipment, containment and sprinklers.

| | Engineer's procedure | Baseline | v2 |
|---|---|---|---|
| Clash check | All disciplines together | Tray against busway only, 0 violations (earlier log) | None run |
| Grader | Issue a clash-free model | 58 clashes, 1 unreached consumer, score 0 | Stub never replaced, score 0 |
| Final message | Report only checks run | "routed clash-free" | "Zero hard clashes" |

The baseline overclaimed its scope; v2 claimed a test it never had a model for.

**A success.** On `data-center-site-model` (1.0, like the baseline) the agent listed all 17 prose requirements and tested each against its delivered IFC file.

**Two judged 1.00 deliverables, read by hand.**

`fill-compaction-acceptance` hides a trap: the lab report passes every density test against the wrong reference (ASTM D698, another borrow pit) and never judges moisture. The agent rebased to ASTM D1557 as specified, checked density and moisture per location, and rejected the lift on two moisture failures. It also blamed the dryness on warm weather, a cause we did not find in the record.

On `fire-solve-convergence` the agent rejected a vendor's "numerical" explanation of plateaued residuals, diagnosed physical plume puffing and specified a transient run. Yet its note has faults an engineer would catch:

- 31 s at 345 min per 40 s is 267.375 min; the note says 266.63. Its six-case total should then be 26 h 44 min, but the note says 26 h 40 min.
- It prints D* = 3.76 m beside f = 1.5·D^(-1/2) = 0.87 Hz, which needs the 3.0 m source diameter; D* gives 0.77 Hz.
- It filled the review block with a dated "/s/" signature and a peer reviewer; neither review took place.

So a local judged 1.00 means "main finding reached", not "fit to issue".

**Turning this into a check.** A code-only audit (no model calls) recomputes written arithmetic, flags sign-offs, undefined symbols and damaged text, and returns only the flags to the worker. Offline on 14 tasks, it raised 13 numeric and format flags in three: both wrong durations, six sign-offs, two undefined symbols, and three flags on a published deliverable whose amounts and maths were destroyed in writing, unnoticed until then. The rules were tuned on these outputs.

**Why we did not adopt it.** With the model (flash-lite, one run per arm), our prior rule required a higher mean or fewer zeros, no task down more than 0.05, and time within 1.3×. Flags fell 12 to 10 on `footing-settlement-verification` and 8 to 2 on `engineers-estimate-check`. On footing, the audited run scored 0.242 against 0.355 and took 2.3 times as long. Both engineers-estimate controls ended in a harness error: inconclusive. Fewer flags did not buy score on the one comparable pair.

**Design source.** A participant's report (Norwin Yu, ["A third of the cost, seven dead ends"](https://norwinyu.github.io/en/blog/agent-harness-measured.html), where a time budget cut cost to about a third).

File-gate activations were not saved; B, C, D were never ablated.

## 5. Efficiency and scaling
Mean per task over the 12 pairs:

| | Baseline | v2 |
|---|---|---|
| Wall-clock | 5,130 s | 1,632 s |
| Input tokens (cached share) | 34.2M (91%) | 9.1M (89%) |
| Output tokens | 408k | 149k |
| Cost, cache read at 10% / 40% / 100% | $6.13 / $13.14 / $27.16 | $1.95 / $3.76 / $7.39 |

Picking the better arm per task, post hoc, gives 0.267, only 0.013 above the baseline: little in-sample headroom from switching designs.

Prices: $0.75 input, $3.75 output per million tokens to 2026-12-31, doubling from 2027. §1 totals use 40% (early billing).

![Figure 2: v2 costs less on all 12 pairs; across 29 tasks, score against run time](analysis/figures/fig2_score_cost.png)

Figure 2b covers all 29 tasks, with run time as cost since 17 lack token counts: 2.9 h for those flash-lite runs, 5.4 h for the twelve v2 runs. Models, machines and caps differ between groups.

Three tasks ran at all three cap settings (one trial each; yen from a gemini-3.5-flash price list):

| Caps | Cost per task | Mean score |
|---|---|---|
| none (baseline) | ¥1,137 | 0.270 |
| 80 turns, 120 min (v2) | ¥586 | 0.271 |
| 40 turns, 45 min (v3) | ¥357 | 0.210 |

Too few to locate a plateau. Five heat-rejection reruns ranged from 0 to 0.300 (mean 0.136), so repeated attempts may gain more than longer ones.

## 6. How far to trust the gain
Our gate, written before measuring, required a positive mean gain with paired-bootstrap probability of at least 0.8. v2 failed: P = 0.35.

A post-hoc margin of 0.02 gives probability 0.89, so we do not claim non-inferiority.

We reran v2 five times on the two largest early gains.

| Task | Baseline (1 run) | v2 first run | v2 reruns, mean (sd) |
|---|---|---|---|
| wind-diaphragm-shear | 0.135 | 0.160 | 0.084 (0.018) |
| heat-rejection-life-cycle-cost | 0.257 | 0.286 | 0.136 (0.134) |

Neither gain survived. With rerun means, the 12-task difference is -0.020 (90% interval -0.043 to +0.003), and the probability of being within the margin falls to about 0.47. Only early winners were rerun, so this is probably pessimistic.

## 7. Cross-model generalisability
We ran v2 unchanged on two free-tier flash-lite models, on six tasks chosen beforehand (per domain, the fewest-step task scoring between 0 and 1, plus the two next fewest).

| Score, one run each | 3.8 flash | 3.5 flash-lite | 3.1 flash-lite |
|---|---|---|---|
| roof-deck-design | 0.250 | 0.124 | 0.029 |
| frame-extension-method | 0.360 | 0.245 | 0.111 |
| division-26-specifications | 0.203 | 0.000 | 0.050 |
| heat-rejection-life-cycle-cost | 0.286 | 0.114 | 0.000 |
| wind-diaphragm-shear | 0.160 | 0.059 | 0.000 |
| mv-conveyance-study | 0.130 | 0.014 | 0.000 |
| Mean (zeros) | 0.231 (0) | 0.093 (1) | 0.032 (3) |
| Mean wall-clock | 1,482 s | 665 s | 419 s |

3.1 scored below 3.5 on five of six (mean -0.061), passing a prior rule (five of six one way, gap at least 0.05). The first two columns are local December runs, 3.1 ran on GitHub Actions on 2027-01-01, and we fixed the comparator after seeing three 3.1 results; 1 January reruns of 3.5 gave 0.215 and 0.074 on frame-extension and mv-conveyance.

Over eight tasks, 3.5 flash-lite was below 3.8 flash on seven and tied one (difference -0.116, 90% interval -0.147 to -0.083). All models are Gemini; no local or non-Gemini model was tested.

## 8. Artifacts and reproducibility
To reproduce, set the row's model and caps in `submission.yaml`, then `eval/run.py <harness dir> --tasks <id>`; scripts: `analysis/`.

| Artifact set | Tasks | Model | Judge | Caps | Run date |
|---|---|---|---|---|---|
| Original | 12 checks-graded | gemini-3.8-flash (Vertex AI) | none needed | 80 turns, 120 min | 2026-12-11 |
| Added | 17 rubric or checks-judge | gemini-3.5-flash-lite (Gemini API, free tier) | gemini-3.5-flash-lite, local | 40 turns, 45 min (eor, les-mesh, pre-application: 80, 120) | 2026-12-30 to 2027-01-02 |

Added runs used the public harness code with only model and caps changed (no checksum recorded), one run each. Public wind and heat artifacts are fifth reruns, so the 12-task mean here is 0.235, not 0.249 (17 tasks: 0.348).

The committed `artifacts/` hold 25 tasks (12 original, 13 flash-lite): 23 are usable, the two routing tasks are empty, and four tasks are absent. Their run scores sum to 0.229 over 29, counting absent as 0. The absent four are app-state tasks whose hidden folders our public upload step skips; Figure 3 takes their scores from run logs. `kit check` passes (mock model).

## 9. Limits
- The declared model and caps are untested.
- We removed the verifier and added A to D at once, so their effects are not separated.
- The relative-path gap in the file gate is unfixed.
- The flash-lite judge may score higher than the official one; not compared.
- No paired rubric tasks; across the 29, model and grading type are confounded.
- Since 1 January, six free-tier runs on five tasks ended in a harness error of unidentified cause.
- Every design choice was made on dev tasks, so dev results are likely optimistic.
