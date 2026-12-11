"""Reproducibility stats: v2 repeats vs baseline single value. Usage: python repro_stats.py repro_summary.tsv"""
import csv, statistics as st, sys
base = {"wind-diaphragm-shear": 0.134921, "heat-rejection-life-cycle-cost": 0.257143}
first = {"wind-diaphragm-shear": 0.160317, "heat-rejection-life-cycle-cost": 0.285714}
rows = [r for r in csv.DictReader(open(sys.argv[1], encoding="utf-8"), delimiter="\t") if r["status"] == "ok"]
for t in base:
    rep = [float(r["score"]) for r in rows if r["task"] == t]
    allv = [first[t]] + rep
    print(f"{t}: baseline(single)={base[t]:.4f}  v2 first={first[t]:.4f}  repeats(n={len(rep)})={[round(x,3) for x in rep]}")
    print(f"   repeats mean={st.mean(rep):.4f} sd={st.stdev(rep):.4f}; all v2 (n={len(allv)}) mean={st.mean(allv):.4f} sd={st.stdev(allv):.4f}; repeats below baseline: {sum(x<base[t] for x in rep)}/{len(rep)}")
    print(f"   cost est yen mean (repeats) = {st.mean(float(r['est_yen']) for r in rows if r['task']==t):.0f}")
