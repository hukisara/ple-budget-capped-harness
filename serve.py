# Copyright 2026. Licensed under the Apache License, Version 2.0.
"""PLE harness: plan -> work -> independent verify/fix loop, with ablation flags.

Built on the kit's `custom-openai` agent loop (agent_core.py: tools, MCP discovery,
context compaction, deadlines). Added here: engineering-practice prompts (general
principles, not task-specific), a verifier role in a fresh context, a requirements
checklist, JSONL tracing. All mechanisms are switchable via env (ablations):
  H_PLAN=1  planner pass     H_VERIFY=1 verifier + fix rounds (H_FIX_ROUNDS, default 2)
  H_GUIDE=1 engineering guide appended to the system prompt
"""
import json
import os
import re
import shlex
import sys
import time

import agent_core
import taskbridge
import robust

FLAG = lambda k, d="1": os.environ.get(k, d) not in ("0", "", "false", "no")
PLAN, VERIFY, GUIDE = FLAG("H_PLAN"), FLAG("H_VERIFY"), FLAG("H_GUIDE")
FIX_ROUNDS = int(os.environ.get("H_FIX_ROUNDS", "2"))
PLAN_SHARE, CHECK_SHARE, MIN_STEP = 0.10, 0.25, 120
TRACE_DIR = os.environ.get("H_TRACE_DIR", "/tmp/trace")
# Procedures A-D (all off by default = baseline): H_MAX_TURNS (turn cap, in agent_core), H_TIME_CAP_MIN (wall-clock
# cap on the work phase), H_FILEGATE (B: deliverable-file gate before done), H_DOCS (C: convert/summarise project
# documents first), H_LEAN_CHECK (D: one brief final check instead of repeated self-verification).
TIME_CAP_MIN = int(os.environ.get("H_TIME_CAP_MIN", "0") or 0)
FILEGATE, DOCS, LEAN_CHECK = FLAG("H_FILEGATE", "0"), FLAG("H_DOCS", "0"), FLAG("H_LEAN_CHECK", "0")
GATE_ROUNDS = 2
ROBUST = FLAG("H_ROBUST", "0")  # survive model failures, force early writes and a wrap-up with tools
COVERAGE = FLAG("H_COVERAGE", "0")  # list and report every required check before concluding
PATH_RE = re.compile(r"(?<![\w.:/-])(/(?:[\w.\-]+/)+[\w.\-]+\.[A-Za-z0-9]{1,6})(?![\w/])")

GUIDE_TEXT = """

Engineering practice (general principles):
- First list every deliverable the task asks for (path, format, required contents) and every constraint, standard or \
code it cites. Use only data, tables and code clauses present in the task files; never recall code/standard values from \
memory when the files provide them, and state any assumption you must make explicitly in the deliverable.
- Keep units explicit; convert once, at the edges. Re-derive key numbers by a second independent method (different \
formula, simple bound, or numeric check) and compare; investigate any disagreement before writing it up.
- Sanity-check physical plausibility (signs, magnitudes, efficiency<=1, safety factors, equilibrium/continuity balance).
- If the task has a checker, schema, size limit or hard constraint, test your deliverable against it yourself; a design \
that violates a hard (safety/feasibility) constraint scores far less than a modest compliant one. Get a compliant \
deliverable written early, then improve the objective (cost, margin, length) without breaking constraints.
- Address every item of the request; do not leave placeholders. Explain method, assumptions, results and checks briefly \
in the deliverable (reviewers read it)."""

PLANNER = """You plan an engineering task that another engineer will carry out in a Linux container without internet. \
Inspect the task files with your tools (read-only; do not create or change files). Reply with a plan: (1) each deliverable \
with exact path and format, (2) the explicit requirement/constraint checklist, numbered, (3) data and method to use, \
(4) independent ways to verify each key result, (5) risks/ambiguities."""

VERIFIER = """You are an independent reviewer of an engineer's work in a Linux container (read-only: do not create, \
modify or delete files). You receive the task, the plan and the engineer's summary. Open every deliverable and check it \
against the task: path/name/format, every requested item, the numbers (recompute key ones by an independent method), \
units, cited standards used correctly from the provided files, hard constraints satisfied, no placeholders. Reply with the \
single word PASS if everything holds; otherwise a numbered list of specific, fixable gaps."""

DOCS_TEXT = """

Documents first: before computing, convert every provided project document (PDF, DOCX, XLSX/CSV, drawings or scans \
with text) into plain text / markdown / CSV notes under /tmp/notes using whatever converters the container has \
(pdftotext, python-docx, openpyxl, pandas, OCR if present), then read those notes instead of raw files. Write a short \
summary of the governing requirements, tables, limits and cited code clauses to /tmp/notes/summary.md and consult it \
while working. If a document cannot be converted, say so and read what you can."""

LEAN_TEXT = """

Self-checking budget: do one concise final check only (every deliverable exists at the required path and is non-empty, \
hard constraints and units are satisfied, no placeholders). Do not loop on re-verification or re-derive results you \
have already cross-checked once; spend the remaining effort on completing the deliverables."""

COVERAGE_TEXT = """

Coverage: when the task asks for a review, a compliance decision or a study, first list every screen or check that the \
governing documents require, not only those the request itself raises, and include what other project records add to \
the quantities being checked. Report a result for each one, or say why it does not apply, before the overall \
conclusion."""

READ_ONLY = {"bash", "read_file", "mcp_find"}


async def missing_deliverables(session, task):
  """B: paths the task text names that do not exist (or are empty) in the container; generic, not task-specific."""
  paths = sorted({p for p in PATH_RE.findall(task)})[:40]
  bad = []
  for p in paths:
    try:
      r = await session.exec(f"test -s {shlex.quote(p)} && echo OK || echo MISSING", timeout_sec=20)
      if "MISSING" in str(r.get("output", "")):
        bad.append(p)
    except Exception:  # gate is best-effort
      return []
  return bad


def tr(event):
  try:
    os.makedirs(TRACE_DIR, exist_ok=True)
    with open(os.path.join(TRACE_DIR, "trace.jsonl"), "a") as f:
      f.write(json.dumps({"t": time.time(), **event}, default=str) + "\n")
  except OSError:
    pass


class Traced(robust.Robust, agent_core.Agent):
  async def run_tool(self, name, args):
    out = await super().run_tool(name, args)
    tr({"role": self.role, "tool": name, "args": json.dumps(args)[:300], "out": out[:300]})
    return out


def make(session, role, system_extra="", task_extra="", read_only=False):
  a = Traced(session)
  a.role = role
  a.system_extra, a.task_extra = system_extra, task_extra
  if read_only:
    a.tools = [t for t in a.tools if t["function"]["name"] in READ_ONLY]
  return a


async def solve(session):
  if not ROBUST:
    return await _solve(session)
  try:
    out = await _solve(session)
  except taskbridge.Cancelled:
    raise
  except Exception as e:  # deliverables on disk are graded; end with `done`, never a crash
    await session.log(f"harness: recovered from {type(e).__name__}: {e}"[:600])
    out = session.final_message
  return out or session.final_message or (
      "The run was interrupted before a summary could be written. Any files already saved are the deliverables.")


async def _solve(session):
  total = session.time_left()
  until = lambda share: 0 if total is None else total * share
  def time_for(wrap):
    left = session.time_left()
    return left is None or left - wrap >= MIN_STEP

  def limit(agent, share):
    """Stop this agent `share` of the total time before the deadline."""
    if total is not None:
      floor = until(share)
      if TIME_CAP_MIN and agent.role == "work":
        floor = max(floor, total - TIME_CAP_MIN * 60)
      agent.margin_floor = agent.finish_margin = floor
    return agent

  task = session.instruction
  plan = ""
  if PLAN:
    p = limit(make(session, "plan", PLANNER, read_only=True), 1 - PLAN_SHARE)
    if ROBUST and p.max_turns:
      p.max_turns = min(p.max_turns, max(20, p.max_turns // 4))  # exploring must not use up a whole budget
    try:
      plan = await p.run()
    except Exception as e:  # planner is optional
      await session.log(f"planner failed: {e!r}")
    session.final_message = ""
    tr({"role": "plan", "text": plan[:4000]})
  extra = ("\n\n## Plan from the planner (correct it where files show it is wrong)\n" + plan) if plan else ""
  sysx = (GUIDE_TEXT if GUIDE else "") + (DOCS_TEXT if DOCS else "") + (LEAN_TEXT if LEAN_CHECK else "") + (COVERAGE_TEXT if COVERAGE else "")
  w = limit(make(session, "work", sysx, extra), CHECK_SHARE)
  if ROBUST:
    w.watch = await robust.Watch.start(session, task)
    summary = await robust.survive(w, lambda: limit(make(session, "work", sysx, extra), CHECK_SHARE))
  else:
    summary = await w.run()
  tr({"role": "work", "summary": summary[:3000]})
  for i in range(GATE_ROUNDS if FILEGATE else 0):
    if not time_for(240):
      break
    bad = await missing_deliverables(session, task)
    tr({"role": "gate", "round": i, "missing": bad})
    if not bad:
      break
    w.finish_margin = max(180, int(until(0.03)))
    if w.max_turns:
      w.turns = max(0, w.max_turns - 10)  # the gate always gets a few turns
    step = w.run(resume="Before finishing: these paths named in the task are missing or empty in the container: "
                          + ", ".join(bad) + ". If any is a required deliverable, create it now (a complete, compliant "
                          "version first), otherwise reply that it is not a deliverable. Then give your summary.")
    try:
      summary = await step or summary
    except taskbridge.Cancelled:
      raise
    except Exception as e:
      if not ROBUST:
        raise
      await session.log(f"harness: gate round failed: {e!r}"[:600])
      break
  if ROBUST:
    keep = session.final_message
    notes = await w.watch.submit_programs(w)
    session.final_message = keep
    if notes:
      summary = session.final_message = "\n".join([summary or keep or "", *notes]).strip()
    await w.watch.fallback(session, summary or session.final_message or plan)
  for i in range(FIX_ROUNDS if VERIFY else 0):
    if not time_for(until(CHECK_SHARE / 2)):
      break
    review = f"## Task\n{task}\n\n## Plan\n{plan}\n\n## Engineer's summary\n{summary}"
    v = limit(make(session, "verify", VERIFIER, review, read_only=True), CHECK_SHARE / 2)
    keep = session.final_message
    verdict = await v.run()
    session.final_message = keep
    tr({"role": "verify", "round": i, "verdict": verdict[:3000]})
    if verdict.strip("*_. \r\n\t").upper() in ("", "PASS") or not time_for(240):
      break
    w.finish_margin = max(180, int(until(0.03)))
    summary = await w.run(resume=f"An independent reviewer found these gaps:\n{verdict}\n\nFix them (verify each fix), then reply with your updated summary of deliverables.") or summary
    tr({"role": "fix", "round": i, "summary": summary[:2000]})
  return summary or session.final_message


if __name__ == "__main__":
  print(f"harness: plan={PLAN} verify={VERIFY} guide={GUIDE}", file=sys.stderr)
  taskbridge.run(solve)
