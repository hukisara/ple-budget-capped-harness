# analysis/

Everything here is derived from runs of this harness; no new measurements are made by these scripts.

| File | Content |
|---|---|
| `results/sub_summary.tsv` | baseline (`base`) and v2 runs on 12 checks tasks: score, seconds, tokens, estimated yen |
| `results/repro_summary.tsv` | five reruns of v2 on two tasks |
| `results/v3_summary.tsv` | v3 (40 turns, 45 min) on three tasks |
| `results/annotations_A.json`, `annotations_B.json` | failure labels from the rule script (A) and the manual reading (B) |
| `results/annotations_*_overclaim.json` | whether the final message claims completion |
| `results/lint_final.txt` | output of `draft_lint.py` on the Writeup |
| `figures/` | Figures 1 to 3 and the cover image, with `make_figures.py` |
| `paired_stats.py`, `repro_stats.py` | paired bootstrap and repeat statistics (`python paired_stats.py results/sub_summary.tsv`) |
| `annotator_agreement.py` | agreement between annotators A and B |
| `failure_annotate_A.py` | annotator A; needs `results/run_features.json`, which is withheld (see the root README, Data note) |

Cost columns are token counts times a stand-in price list (gemini-3.5-flash list price). Billing came to about 1.16 times the estimate.
