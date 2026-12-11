"""Annotator A: deterministic rule-based failure labelling from grader fields (no model call).
Input: results/run_features.json. Output: results/annotations_A.json  {run: label}.
Labels: FULL | HARD_CONSTRAINT (a hard gate/feasibility field is violated) | COVERAGE (required items missed)
        | OBJECTIVE (hard constraints met, objective/quality score < 1) | UNATTRIBUTED (no sub-scores exposed)"""
import json, sys, os
here = os.path.dirname(os.path.abspath(__file__))
runs = json.load(open(os.path.join(here, "results", "run_features.json"), encoding="utf-8"))

def label(r):
    m = r["metrics"]; s = float(m.get("combined_score", r["reward"] or 0))
    if s >= 0.999:
        return "FULL"
    hard = (
        m.get("hard_pass_rate", 1) is not None and float(m.get("hard_pass_rate", 1)) < 1
        or m.get("feasible_all_scenarios") is False
        or float(m.get("clash_count", 0) or 0) > 0
        or float(m.get("violation_rate", 0) or 0) > 0
        or any(k.startswith("gates.") and k.endswith(("passed", "gate_1_no_hard_clash")) and v is False for k, v in m.items())
        or m.get("valid") == 0.0 or m.get("parse_ok") is False
    )
    if hard:
        return "HARD_CONSTRAINT"
    rec = [float(v) for k, v in m.items() if k in ("register_recall_hard", "register.recall_hard", "recall_hard") and v is not None]
    items = [v for k, v in m.items() if k.startswith("per_item.") and isinstance(v, (int, float))]
    if (rec and min(rec) < 1) or (items and min(items) < 1):
        return "COVERAGE"
    obj = [float(m[k]) for k in ("objective_raw", "mean_objective", "mean_O", "mean_O_prime") if k in m and m[k] is not None]
    if obj and min(obj) < 1:
        return "OBJECTIVE"
    return "UNATTRIBUTED"

out = {r["run"]: label(r) for r in runs}
json.dump(out, open(os.path.join(here, "results", "annotations_A.json"), "w"), indent=1)
from collections import Counter
print(Counter(out.values()))

# --- A2: self-report dimension (does the final message assert completion/verification?) ---
import re
CLAIM = re.compile(r"\bverified\b|\bvalidated\b|\bcomplete(d)?\b|clash-free|fully (prepared|reconciled)|\bresolved\b", re.I)
claims = {r["run"]: int(bool(CLAIM.search(r["final"] or ""))) for r in runs if out[r["run"]] != "FULL"}
json.dump(claims, open(os.path.join(here, "results", "annotations_A_overclaim.json"), "w"), indent=1)
print("A2 overclaim (non-FULL runs):", sum(claims.values()), "/", len(claims))
