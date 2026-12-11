#!/usr/bin/env python3
"""Read-only lint of a PLE Writeup draft. Never edits the draft.
Usage: python3 draft_lint.py agent-harness/writeup-draft.md [--json]
Part 1 = text between '# Part 1' and '# Part 2' (or EOF)."""
import re, sys, json

def main(path):
    t = open(path, encoding="utf8").read()
    m1 = re.search(r"^# Part 1.*$", t, re.M); m2 = re.search(r"^# Part 2.*$", t, re.M)
    body = t[m1.end():m2.start()] if m1 and m2 else t
    # words
    def words(s): return len(re.findall(r"[A-Za-z0-9][A-Za-z0-9_.\-/'%$]*", s))
    nofig = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", body)
    ph = re.findall(r"\[\[.*?\]\]", body, re.S)
    resolved = re.sub(r"\[\[.*?\]\]", "", nofig, flags=re.S)
    heads = re.findall(r"^(#{2,3}) (.+)$", body, re.M)
    figs = re.findall(r"!\[([^\]]*)\]\(([^)]*)\)", body)
    fig_ph = [f for f in figs if "placeholder" in f[0].lower()]
    tables = len(re.findall(r"^\|[-| :]+\|$", body, re.M))
    sents = [s for s in re.split(r"(?<=[.!?])\s+", re.sub(r"\|.*\|", "", nofig)) if len(s.split()) > 2]
    lens = sorted(len(s.split()) for s in sents)
    ai = {
      "em_dash": len(re.findall("—", body)),
      "not_x_but_y": len(re.findall(r"\b(not|no) [^.;]{0,60}\b(but|rather than|instead)\b", body, re.I)),
      "we_do_not_claim": len(re.findall(r"we (do )?(\*\*)?not(\*\*)? claim|make no .* claim", body, re.I)),
      "bold_runs": len(re.findall(r"\*\*[^*]+\*\*", body)),
      "bracket_hedge": len(re.findall(r"\b(plausibly|consistent with|may|might|could|hypothes[ei]s|provisional|post-hoc)\b", body, re.I)),
      "buzz": len(re.findall(r"\b(leverage|robust|seamless|comprehensive|holistic|novel|cutting-edge|delve|crucial|pivotal|underscore|showcase|tapestry|landscape)\b", body, re.I)),
    }
    first_para = re.search(r"## 1\. .*?\n(.*?)\n\n(.*?)\n", body, re.S)
    out = {
      "part1_words_all": words(nofig),
      "part1_words_excluding_placeholders": words(resolved),
      "placeholders_[[ ]]": len(ph),
      "figures_total": len(figs), "figures_placeholder": len(fig_ph),
      "tables": tables, "headings": [h[1] for h in heads],
      "sentences": len(sents), "sent_len_median": lens[len(lens)//2] if lens else 0,
      "sent_len_gt35": sum(1 for l in lens if l > 35),
      "sent_len_gt40": sum(1 for l in lens if l > 40),
      "ai_tells": ai,
      "has_40char_sha_literal": bool(re.search(r"\b[0-9a-f]{40}\b", body)),
      "has_project_links_mention": "Project Links" in body,
      "headline_in_first_150_words": None,
      "mentions_licensed_engineer": bool(re.search(r"licensed engineer|human engineer|engineer'?s workflow", body, re.I)),
      "mentions_plateau": bool(re.search(r"plateau|saturat", body, re.I)),
      "cross_model_results_present": not bool(re.search(r"\[\[Cross-model table", body)),
      "audience_statement": bool(re.search(r"ML researchers|non-engineer|reader.*(not|no) .*engineer", body, re.I)),
    }
    s1 = re.search(r"## 1\. Summary\s*(.*?)(?=\n## 2)", body, re.S)
    if s1:
        fw = " ".join(s1.group(1).split()[:150])
        out["headline_in_first_150_words"] = bool(re.search(r"\b0\.30|matched|30%|P = 0\.41|score", fw))
        out["summary_first_150_words"] = fw
    return out

if __name__ == "__main__":
    r = main(sys.argv[1])
    if "--json" in sys.argv: print(json.dumps(r, ensure_ascii=False, indent=1))
    else:
        for k, v in r.items():
            if k != "summary_first_150_words": print(f"{k}: {v}")
