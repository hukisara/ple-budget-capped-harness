"""Generate Writeup figures from saved results (no new measurements). Usage: python make_figures.py  (run from anywhere)
Inputs : ../results/{sub_summary,repro_summary,v3_summary}.tsv, annotations_B.json
Outputs: fig1_architecture.png, fig2_score_cost.png, fig3_failures.png, cover.png (this folder)"""
import csv, json, os, statistics as st
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
plt.rcParams["font.family"] = "DejaVu Sans"
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch

here = os.path.dirname(os.path.abspath(__file__))
res = os.path.join(here, "..", "results")
OI = {"base": "#D55E00", "v2": "#0072B2", "v3": "#009E73"}  # Okabe-Ito, colour-blind safe
plt.rcParams.update({"font.size": 11, "axes.titlesize": 12, "axes.labelsize": 11, "figure.dpi": 100})
tsv = lambda f: list(csv.DictReader(open(os.path.join(res, f), encoding="utf-8"), delimiter="\t"))
NL = chr(10)


def fig1():
    fig, ax = plt.subplots(figsize=(13, 6.4)); ax.set_xlim(0, 26); ax.set_ylim(0, 12); ax.axis("off")

    def box(x, y, w, h, lines, fc="#FFFFFF", ls="-", fs=9.5):
        ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.08", fc=fc, ec="#222222", ls=ls, lw=1.4))
        ax.text(x + w / 2, y + h / 2, NL.join(lines), ha="center", va="center", fontsize=fs)

    def arrow(x1, y1, x2, y2, ls="-", c="#222222"):
        ax.add_patch(FancyArrowPatch((x1, y1), (x2, y2), arrowstyle="-|>", mutation_scale=14, lw=1.3, ls=ls, color=c))

    box(0.3, 7.6, 3.9, 3.2, ["Task statement", "+ task container", "(files, MCP tools)"], fc="#F2F2F2")
    box(5.2, 7.6, 4.8, 3.2, ["Planner (read-only)", "requirement checklist,", "verification plan", "serve.py: PLANNER"], fc="#E8F1FA")
    box(11.0, 7.6, 8.4, 3.2, ["Worker agent loop (bash / read / write / MCP)", "kit loop: agent_core.py",
                             "system prompt adds: engineering guide,", "(C) convert documents to text notes first (H_DOCS),",
                             "(D) one concise final check (H_LEAN_CHECK)"], fc="#E8F1FA")
    box(20.6, 7.6, 5.1, 3.2, ["Budget (A)", "turn cap H_MAX_TURNS", "time cap H_TIME_CAP_MIN", "(measured: 80 turns,", "120 min)"], fc="#FDF3E1")
    arrow(4.2, 9.2, 5.2, 9.2); arrow(10.0, 9.2, 11.0, 9.2); arrow(20.6, 9.2, 19.4, 9.2, c="#555555")
    box(11.0, 3.8, 6.4, 2.6, ["Deliverable gate (B)", "named path exists and non-empty?", "resume worker, max 2x", "missing_deliverables()"], fc="#FDF3E1")
    box(20.6, 3.8, 5.1, 2.6, ["Deliverables in container", "+ final message", "-> kit grader"], fc="#E5F5EC")
    arrow(13.4, 7.6, 13.4, 6.4); arrow(17.4, 5.1, 20.6, 5.1)
    arrow(15.8, 6.4, 15.8, 7.6, ls=":", c="#B07000"); ax.text(16.1, 6.9, "resume if missing", fontsize=9, color="#8A5A00")
    box(0.3, 0.4, 11.4, 2.2, ["Trace: JSONL line for every tool call (H_TRACE_DIR)",
                              "model reached only through the kit proxy; no task names, no grader access"], fc="#F2F2F2", fs=9)
    box(14.0, 0.4, 11.7, 2.2, ["Baseline only, removed in v2 (runs after the gate stage):",
                               "independent verifier in a fresh context + up to 2 fix rounds (H_VERIFY, H_FIX_ROUNDS)"], fc="#FBEAEA", ls="--", fs=9)
    arrow(17.4, 3.9, 19.0, 2.6, ls="--", c="#B03030")
    ax.set_title("Figure 1. Harness architecture: plan, work under a budget (with document and self-check instructions), gate on files", loc="left", fontsize=12)
    fig.tight_layout(); fig.savefig(os.path.join(here, "fig1_architecture.png"), dpi=170); plt.close(fig)


def fig2():
    sub = tsv("sub_summary.tsv"); rep = tsv("repro_summary.tsv"); v3 = tsv("v3_summary.tsv")
    by = {}
    for r in sub:
        by.setdefault(r["task"], {})[r["cfg"]] = r
    fig, (ax, ax2) = plt.subplots(1, 2, figsize=(14.6, 5.8), gridspec_kw={"width_ratios": [1.45, 1]})
    for t, d in by.items():
        if "base" in d and "v2" in d:
            ax.annotate("", xy=(float(d["v2"]["est_yen"]), float(d["v2"]["score"])), xytext=(float(d["base"]["est_yen"]), float(d["base"]["score"])),
                        arrowprops=dict(arrowstyle="-|>", color="#999999", lw=0.9))
    ax.scatter([float(d["base"]["est_yen"]) for d in by.values() if "base" in d], [float(d["base"]["score"]) for d in by.values() if "base" in d],
               s=55, marker="o", color=OI["base"], label="baseline (plan + verify/fix), n=12 tasks", zorder=3)
    ax.scatter([float(d["v2"]["est_yen"]) for d in by.values() if "v2" in d], [float(d["v2"]["score"]) for d in by.values() if "v2" in d],
               s=55, marker="s", color=OI["v2"], label="v2 (budget, gate, digest, lean check), n=12", zorder=3)
    ax.scatter([float(r["est_yen"]) for r in v3], [float(r["score"]) for r in v3], s=70, marker="^", color=OI["v3"],
               label="v3 (40 turns, 45 min), n=3 tasks", zorder=4)
    for t in ("wind-diaphragm-shear", "heat-rejection-life-cycle-cost"):
        rr = [r for r in rep if r["task"] == t and r["status"] == "ok"]
        ys = [float(r["score"]) for r in rr]; xs = [float(r["est_yen"]) for r in rr]
        wind = t.startswith("wind")
        ax.annotate("v2 repeats: " + ("wind" if wind else "heat"), xy=(st.mean(xs), st.mean(ys)),
                    xytext=(st.mean(xs) * 1.3, st.mean(ys) + (-0.08 if wind else 0.12)), fontsize=8.5,
                    arrowprops=dict(arrowstyle="-", color="#999999"))
        ax.errorbar(st.mean(xs), st.mean(ys), yerr=st.stdev(ys), fmt="D", color=OI["v2"], mfc="white", ms=8, capsize=4, zorder=5,
                    label="v2 repeats (mean +/- sd, n=5)" if wind else None)
    ax.set_xscale("log"); ax.set_xlabel("Estimated cost per task (yen, log scale; token counts x stand-in price list)")
    ax.set_ylabel("Task score (0-1, kit grader)")
    ax.set_ylim(-0.03, 1.05); ax.grid(alpha=0.25, which="both"); ax.legend(loc="center right", fontsize=9, frameon=True)
    ax.text(float(by["data-center-site-model"]["v2"]["est_yen"]) * 1.02, 0.94, "full score in both arms", fontsize=9, color="#333333")
    ax.set_title("Figure 2a. About a third of the cost, score parity not shown: 12 paired tasks, gemini-3.8-flash" + NL +
                 "mean 0.254 -> 0.249 (-0.020 with rerun means); cost -68%; arrows run baseline -> v2", loc="left", fontsize=11)
    # 2b: all 29 tasks, score against wall-clock (tokens were not kept for the 17 later tasks)
    d29 = json.load(open(os.path.join(res, "dev29_2027-01-02.json"), encoding="utf-8"))
    secs = {t: float(d["v2"]["seconds"]) for t, d in by.items()}
    for model, marker, col, lab in (("gemini-3.8-flash", "s", OI["v2"], "gemini-3.8-flash, local, n=12"),
                                    ("gemini-3.5-flash-lite", "o", OI["v3"], "gemini-3.5-flash-lite, free tier, n=17")):
        pts = [(secs[r["task"]] if model == "gemini-3.8-flash" else r["seconds"], r["reward"]) for r in d29 if r["model"] == model]
        ax2.scatter([x for x, _ in pts], [y for _, y in pts], s=45, marker=marker, color=col, label=lab)
    ax2.set_xscale("log"); ax2.set_xlabel("Wall-clock per task (s, log scale)"); ax2.set_ylim(-0.03, 1.05)
    ax2.grid(alpha=0.25, which="both"); ax2.legend(loc="center", fontsize=8.5)
    ax2.set_title("Figure 2b. All 29 dev tasks: score against run time" + NL +
                  "environments and caps differ between the two groups", loc="left", fontsize=11)
    fig.text(0.01, 0.005, "Cost: tokens x gemini-3.5-flash list price (stand-in); billed total was about 1.16x the estimate. Judge: none (checks-graded tasks).",
             fontsize=7.5, color="#444444")
    fig.tight_layout(rect=(0, 0.02, 1, 1))
    fig.savefig(os.path.join(here, "fig2_score_cost.png"), dpi=170); plt.close(fig)


def fig3():
    lab = json.load(open(os.path.join(res, "annotations_B.json"), encoding="utf-8"))
    sub = tsv("sub_summary.tsv"); tasks = sorted({r["task"] for r in sub if r["cfg"] == "base"})
    cats = ["FULL", "HARD_CONSTRAINT", "COVERAGE", "INVALID_DELIVERABLE", "UNATTRIBUTED"]
    names = {"FULL": "full score", "HARD_CONSTRAINT": "hard constraint/gate not met", "COVERAGE": "required items missed",
             "INVALID_DELIVERABLE": "kit stub left in place (valid=0)", "UNATTRIBUTED": "partial score, no sub-scores saved"}
    cols = {"FULL": "#009E73", "HARD_CONSTRAINT": "#D55E00", "COVERAGE": "#E69F00", "INVALID_DELIVERABLE": "#CC79A7", "UNATTRIBUTED": "#999999"}
    hat = {"FULL": "", "HARD_CONSTRAINT": "//", "COVERAGE": "..", "INVALID_DELIVERABLE": "xx", "UNATTRIBUTED": ""}
    cnt = {c: {"base": 0, "v2": 0} for c in cats}
    for t in tasks:
        for cfg in ("base", "v2"):
            cnt[lab.get("sub-%s-%s" % (cfg, t), "UNATTRIBUTED")][cfg] += 1
    fig, ax = plt.subplots(figsize=(8.6, 4.4)); left = {"base": 0, "v2": 0}; used = set()
    for c in cats:
        for i, cfg in enumerate(("base", "v2")):
            n = cnt[c][cfg]
            if n:
                ax.barh(i, n, left=left[cfg], color=cols[c], hatch=hat[c], edgecolor="white", label=names[c] if c not in used else None)
                used.add(c)
                ax.text(left[cfg] + n / 2, i, str(n), ha="center", va="center", fontsize=11, fontweight="bold",
                        color="black" if c in ("COVERAGE", "UNATTRIBUTED") else "white")
                left[cfg] += n
    ax.set_yticks([0, 1]); ax.set_yticklabels(["baseline", "v2"]); ax.set_xlabel("Runs (12 tasks measured of 29; one trial per task per arm)")
    ax.set_xlim(0, 12); ax.invert_yaxis(); ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.2), ncol=2, fontsize=8.5, frameon=False)
    ax.set_title("Figure 3. Where points were lost: constraints and missing items, not crashes" + NL +
                 "no crashes or timeouts; 17 of 20 annotated imperfect final messages claimed completion", loc="left", fontsize=11)
    fig.tight_layout(); fig.savefig(os.path.join(here, "fig3_failures.png"), dpi=170, bbox_inches="tight"); plt.close(fig)
    json.dump(cnt, open(os.path.join(here, "fig3_counts.json"), "w"), indent=1)


def cover(second="score parity not shown", out="cover.png"):
    fig = plt.figure(figsize=(12, 6.3), facecolor="#0F2A43")
    fig.text(0.05, 0.78, "One-third the cost," + NL + second, color="white", fontsize=min(34, int(700 / len(second))), fontweight="bold", va="top")
    fig.text(0.05, 0.40, "A budget-capped harness for" + NL + "Physical-Engineering's Last Exam" + NL +
             "12 paired dev tasks:" + NL + "cost -68%, score 0.254 -> 0.249" + NL +
             "(" + chr(0x2212) + "0.020 with rerun means)", color="#CFE3F5", fontsize=15, va="top")
    ax = fig.add_axes([0.58, 0.14, 0.38, 0.72], facecolor="#16385A")
    by = {}
    for r in tsv("sub_summary.tsv"):
        by.setdefault(r["task"], {})[r["cfg"]] = r
    for d in by.values():
        if "base" in d and "v2" in d:
            ax.annotate("", xy=(float(d["v2"]["est_yen"]), float(d["v2"]["score"])), xytext=(float(d["base"]["est_yen"]), float(d["base"]["score"])),
                        arrowprops=dict(arrowstyle="-|>", color="#9FB7CC", lw=1))
    ax.scatter([float(d["base"]["est_yen"]) for d in by.values() if "base" in d], [float(d["base"]["score"]) for d in by.values() if "base" in d],
               color="#FF9E5E", s=40, label="baseline")
    ax.scatter([float(d["v2"]["est_yen"]) for d in by.values() if "v2" in d], [float(d["v2"]["score"]) for d in by.values() if "v2" in d],
               color="#6FC3FF", marker="s", s=40, label="v2")
    ax.set_xscale("log"); ax.tick_params(colors="white", which="both")
    ax.set_xticks([500, 1000, 2000, 4000]); ax.set_xticklabels(["500", "1000", "2000", "4000"]); ax.minorticks_off()
    for s in ax.spines.values():
        s.set_color("#9FB7CC")
    ax.set_xlabel("est. cost per task (yen)", color="white"); ax.set_ylabel("score", color="white")
    ax.legend(facecolor="#16385A", labelcolor="white", fontsize=10)
    fig.savefig(os.path.join(here, out), dpi=130, facecolor=fig.get_facecolor()); plt.close(fig)


if __name__ == "__main__":
    fig1(); fig2(); fig3(); cover(); print("figures written to", here)
