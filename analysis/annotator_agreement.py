"""Agreement between annotator A (rules) and B (manual reading of digests). Prints % agreement and Cohen's kappa."""
import json, os
from collections import Counter
here = os.path.dirname(os.path.abspath(__file__)); R = lambda f: json.load(open(os.path.join(here, "results", f)))
def kappa(a, b):
    n = len(a); po = sum(x == y for x, y in zip(a, b)) / n
    ca, cb = Counter(a), Counter(b); pe = sum(ca[k] * cb[k] for k in set(ca) | set(cb)) / n**2
    return po, (po - pe) / (1 - pe) if pe < 1 else 1.0
A, B = R("annotations_A.json"), R("annotations_B.json")
keys = sorted(A); print("runs:", len(keys))
po, k = kappa([A[x] for x in keys], [B[x] for x in keys]); print(f"primary label (strict): agreement {po:.2f}, kappa {k:.2f}")
mg = lambda l: "HARD_CONSTRAINT" if l == "INVALID_DELIVERABLE" else l
po, k = kappa([A[x] for x in keys], [mg(B[x]) for x in keys]); print(f"primary label (INVALID merged into HARD): agreement {po:.2f}, kappa {k:.2f}")
print("confusion A->B:", dict(Counter((A[x], B[x]) for x in keys if A[x] != B[x])))
failed = [x for x in keys if A[x] != "FULL"]
po, k = kappa([A[x] if A[x]=='x' else A[x] for x in failed], [mg(B[x]) for x in failed]); print(f"non-FULL only (n={len(failed)}): agreement {po:.2f}, kappa {k:.2f}")
OA, OB = R("annotations_A_overclaim.json"), R("annotations_B_overclaim.json")
ks = sorted(OA); po, k = kappa([OA[x] for x in ks], [OB[x] for x in ks]); print(f"overclaim flag (n={len(ks)}): agreement {po:.2f}, kappa {k:.2f}; A=1:{sum(OA.values())} B=1:{sum(OB.values())}")
print("overclaim disagreements:", [x for x in ks if OA[x] != OB[x]])
