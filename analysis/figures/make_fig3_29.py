"""Figure 3 (29 dev tasks): per-task dev score coloured by failure class.

Input: ../results/dev29_2027-01-02.json (built from the public artifacts manifest for 12 tasks and the
GitHub Actions run logs up to 2027-01-02 for 17 tasks). Output: fig3_failures_29.png, fig3_counts_29.json.
Run: python make_fig3_29.py [path to dev29 json]   (needs matplotlib)
"""
import json, os
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Patch

here = os.path.dirname(os.path.abspath(__file__))
import sys
src = sys.argv[1] if len(sys.argv) > 1 else os.path.join(here, "..", "results", "dev29_2027-01-02.json")
rows = json.load(open(src, encoding="utf-8"))
names = {
    "FULL": "full score",
    "HARD_CONSTRAINT": "hard constraint or gate not met",
    "COVERAGE": "required items missed",
    "INVALID_DELIVERABLE": "kit stub left in place (nothing gradable)",
    "UNATTRIBUTED": "partial, no sub-scores saved",
    "PARTIAL_JUDGED": "partial credit from judge (rubric)",
    "ZERO_GRADED": "finished, judged 0",
    "CRASH_MODEL_API": "harness exited early on model-API errors (free-tier 429/503)",
    "UNGRADED_JUDGE_QUOTA": "not graded: judge hit free-tier quota (counts 0)",
}
cols = {"FULL": "#009E73", "HARD_CONSTRAINT": "#D55E00", "COVERAGE": "#E69F00", "INVALID_DELIVERABLE": "#CC79A7",
        "UNATTRIBUTED": "#999999", "PARTIAL_JUDGED": "#56B4E9", "ZERO_GRADED": "#000000", "CRASH_MODEL_API": "#F0E442", "UNGRADED_JUDGE_QUOTA": "#F0E442"}
order = list(names)
HATCHED = ("CRASH_MODEL_API", "UNGRADED_JUDGE_QUOTA")
rows = sorted(rows, key=lambda r: (r["model"], order.index(r["class"]), -r["reward"]))
fig, ax = plt.subplots(figsize=(9.0, 9.2))
for i, r in enumerate(rows):
    w = max(r["reward"], 0.012)
    ax.barh(i, w, color=cols[r["class"]], edgecolor="#333333" if r["class"] in HATCHED else "white",
            hatch="//" if r["class"] in HATCHED else "")
    ax.text(r["reward"] + 0.015, i, "%.2f" % r["reward"], va="center", fontsize=7.5)
labels = ["%s  [%s]" % (r["task"], {"checks": "C", "rubric": "R", "checks-judge": "CJ"}[r["grading"]]) for r in rows]
ax.set_yticks(range(len(rows))); ax.set_yticklabels(labels, fontsize=7.5); ax.invert_yaxis()
split = sum(1 for r in rows if r["model"] == "gemini-3.5-flash-lite")
ax.axhline(split - 0.5, color="#444444", lw=0.8, ls="--")
lite_caps = sorted({r.get("caps", "40 turns / 45 min") for r in rows if r["model"] == "gemini-3.5-flash-lite"})
n80 = sum(r["model"] == "gemini-3.5-flash-lite" and r.get("caps") == "80 turns / 120 min" for r in rows)
ax.text(1.0, split / 2 - 0.5, "gemini-3.5-flash-lite\n" + "\n".join(c.replace("40 turns / 45 min", "40 turns / 45 min")
        .replace("80 turns / 120 min", "80 turns / 120 min (%d tasks)" % n80) for c in lite_caps) + "\nlocal judge: flash-lite",
        ha="right", va="center", fontsize=8)
ax.text(1.0, split + (len(rows) - split) / 2 - 0.5, "gemini-3.8-flash\n80 turns / 120 min\nchecks-graded, no judge",
        ha="right", va="center", fontsize=8)
ax.set_xlim(0, 1.12); ax.set_xlabel("Local dev score per task (one trial). C = checks, R = rubric, CJ = checks + judge")
mean = sum(r["reward"] for r in rows) / len(rows)
ax.set_title("Figure 3. Failure breakdown on the 29 dev tasks (local mean %.3f)\n"
             "full scores: %d; zero scores: %d stubs, %d judged 0" % (mean,
             *[sum(r["class"] == c for r in rows) for c in ("FULL", "INVALID_DELIVERABLE", "ZERO_GRADED")]), loc="left", fontsize=10.5)
used = [c for c in order if any(r["class"] == c for r in rows)]
ax.legend(handles=[Patch(facecolor=cols[c], hatch="//" if c in HATCHED else "", edgecolor="#333333", label=names[c])
                   for c in used], loc="upper center", bbox_to_anchor=(0.42, -0.06), ncol=2, fontsize=7.5, frameon=False)
fig.tight_layout(); fig.savefig(os.path.join(here, "fig3_failures_29.png"), dpi=170, bbox_inches="tight"); plt.close(fig)
cnt = {}
for r in rows:
    cnt.setdefault(r["model"], {}).setdefault(r["class"], 0); cnt[r["model"]][r["class"]] += 1
json.dump({"mean29": round(mean, 4), "counts": cnt}, open(os.path.join(here, "fig3_counts_29.json"), "w"), indent=1)
print("mean29", round(mean, 4), cnt)
