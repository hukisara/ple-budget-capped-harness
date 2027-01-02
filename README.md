# ple-budget-capped-harness

Entry for the Kaggle competition "Agent Harness on Physical-Engineering's Last Exam".

- Declared model: `google-cloud/gemini-3.8-flash`
- License: Apache-2.0
- Writeup: [WRITEUP.md](WRITEUP.md) (the Kaggle Writeup has the same text plus the commit SHA in Project Links)

## What it is

A plan-and-work agent harness on the competition kit's `custom-openai` loop (`agent_core.py` and `taskbridge.py` come from the kit, Apache-2.0). `serve.py` adds the pipeline:

1. read-only planner that writes a requirement checklist (`H_PLAN`)
2. worker loop under a turn cap and a wall-clock cap (`H_MAX_TURNS`, `H_TIME_CAP_MIN`). Its system prompt also asks it to convert the project documents into text notes first (`H_DOCS`) and to make one concise final check (`H_LEAN_CHECK`); these two are instructions, not separate stages
3. deliverable-file gate: absolute paths named in the task must exist and be non-empty, otherwise the worker is resumed, at most twice (`H_FILEGATE`)

The baseline in the Writeup drops the caps, the gate and the two instructions and adds an independent verifier and up to two fix rounds (`H_VERIFY=1`, `H_FIX_ROUNDS=2`). The `env` block of `submission.yaml` in this commit is the v2 setting described in the Writeup. Every mechanism is an environment flag, so each can be switched off.

## Result in one paragraph

On 12 checks-graded dev tasks (one trial each, gemini-3.8-flash), v2 scored 0.249 against 0.254 for the baseline, at 32% of the estimated cost and 27% of the input tokens. The score gain was not significant (paired-bootstrap P(gain) = 0.35), and reruns of the two tasks that looked best did not reproduce the gain. Details, limits and the failure analysis are in the Writeup.

## Layout

| Path | Content |
|---|---|
| `submission.yaml`, `serve.py`, `agent_core.py`, `taskbridge.py`, `requirements.txt`, `LICENSE` | the harness (code as run for `artifacts/`; `submission.yaml` changed model and caps afterwards) |
| `artifacts/` | outputs of this harness on the dev tasks it was run on, exported by the kit's `eval/run.py` |
| `analysis/` | per-run result tables, annotation labels, figure and statistics scripts (see `analysis/README.md`) |
| `WRITEUP.md` | the Writeup text |

## How artifacts/ were generated

- 12 checks-graded tasks: this harness on `gemini-3.8-flash`, 80 turns / 120 min. 10 have graded deliverables; the two data-hall routing tasks hold none, because the kit's submission stub was never replaced.
- 11 rubric or judged tasks: this harness on `gemini-3.5-flash-lite` (free tier), 40 turns / 45 min, imported from the run outputs with `kit artifacts --from`. Newest completed run per task, not the best.
- 1 further task (`eor-review-corrections`): `gemini-3.5-flash-lite`, 80 turns / 120 min, completed run (graded 0.067).
- The other 5 dev tasks have no folder here yet and count 0. `kit artifacts` reports this as warnings and accepts the commit.
- `submission.yaml` now declares the Stage 2 target, `google-cloud/claude-opus-5-5`, with 200 turns / 300 min. **Neither this model nor these caps have been measured by us.** Every score in this repository comes from the models and caps named next to it.
- `trajectory.json` files are not in the current tree: they are optional, never graded, and quote gated task files.

## Reproduce

```bash
git clone https://github.com/hukisara/ple-budget-capped-harness
# in a clone of the competition kit (Linux or WSL2, Docker, uv, a model proxy):
uv run python -m kit check ../ple-budget-capped-harness
# to repeat a measured row, first set model_api, H_MAX_TURNS and H_TIME_CAP_MIN in submission.yaml to that row's values
# (as committed, submission.yaml names the unmeasured Stage 2 target)
uv run python eval/run.py ../ple-budget-capped-harness --tasks wind-diaphragm-shear
```

Our measurements used a local Vertex AI proxy and a patched network-policy sidecar (the WSL2 kernel lacks a firewall module), so they are not the official environment.

## Fair play

The harness code contains no task names, no grader or test paths and no reference answers. The check was a `grep` over the six harness files for the 29 dev task ids and for grader, test and reward paths: 0 hits, apart from one comment in the kit's `taskbridge.py`. The only network destination is the declared model endpoint through the kit proxy.

## Data note

Per-run files that include grader sub-scores and agent summaries of the gated dev tasks are not published here, because the dataset terms forbid redistributing the data. The label files and result tables in `analysis/results/` are included.
