"""Paired baseline-vs-v2 stats from ~/runs/sub_summary.tsv (copied as TSV on stdin or path arg). Usage: python paired_stats.py summary.tsv"""
import csv, random, sys, statistics as st

rows = list(csv.DictReader(open(sys.argv[1], encoding="utf-8"), delimiter="\t"))
by = {}
for r in rows:
    if r["score"] in ("NORESULT", ""):
        continue
    by.setdefault(r["task"], {})[r["cfg"]] = r
pairs = {t: d for t, d in by.items() if "base" in d and "v2" in d}
diff = {t: float(d["v2"]["score"]) - float(d["base"]["score"]) for t, d in pairs.items()}
n = len(diff)
vals = list(diff.values())
random.seed(0)
B = 20000
boots = [st.mean(random.choices(vals, k=n)) for _ in range(B)]
f = lambda k, c: sum(float(d[c][k]) for d in pairs.values())
print(f"n_pairs={n}")
for t, v in diff.items():
    d = pairs[t]
    print(f"  {t:34s} base={float(d['base']['score']):.4f} v2={float(d['v2']['score']):.4f} diff={v:+.4f}  yen {d['base']['est_yen']}->{d['v2']['est_yen']}  sec {d['base']['seconds']}->{d['v2']['seconds']}")
print(f"mean score base={f('score','base')/n:.4f} v2={f('score','v2')/n:.4f} mean diff={st.mean(vals):+.4f}")
print(f"P(gain>0)={sum(b>0 for b in boots)/B:.2f}  P(diff>=-0.02)={sum(b>=-0.02 for b in boots)/B:.2f}  P(diff>=-0.03)={sum(b>=-0.03 for b in boots)/B:.2f}")
print(f"cost ratio v2/base={f('est_yen','v2')/f('est_yen','base'):.2f}  time ratio={f('seconds','v2')/f('seconds','base'):.2f}  input-token ratio={f('in','v2')/f('in','base'):.2f}")
print(f"est yen total base={f('est_yen','base'):.0f} v2={f('est_yen','v2'):.0f}; mean per task base={f('est_yen','base')/n:.0f} v2={f('est_yen','v2')/n:.0f}")
