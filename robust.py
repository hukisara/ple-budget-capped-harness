# Copyright 2026. Licensed under the Apache License, Version 2.0.
"""Keeps deliverables on disk when a run goes wrong (switched on by H_ROBUST=1).

Generic mechanisms only, nothing task-specific:
  * a checkpoint nudge when no requested output file has been written yet,
  * one wrap-up nudge, with tools still enabled, before the turn or time budget ends or when the disk runs low,
  * waiting and retrying after the model endpoint fails, then restarting from the files on disk,
  * a last-resort text deliverable when a requested report was never written,
  * a last-resort program when a requested .py output is still missing or still the stub it started as.
"""
import asyncio
import os
import re
import shlex
import sys

import agent_core
import taskbridge

SCALE = float(os.environ.get("H_WAIT_SCALE", "1") or 1)  # tests shorten every wait with this
agent_core.RETRY_WAITS = tuple(w * SCALE for w in agent_core.RETRY_WAITS)
WAITS = tuple(w * SCALE for w in (30, 120, 300, 600))  # after agent_core's own retries have been used up
RETRY_BUDGET = int(os.environ.get("H_RETRY_BUDGET_SEC", "1800") or 0)
CHECKPOINT_SHARE, WRAP_SHARE, WRAP_TURNS, WRAP_SEC = 0.4, 0.1, 8, 300
EXT = r"(?:md|txt|docx|xlsx|csv|json|pdf|ifc|dxf|zip|py|inp)"
# absolute, ./relative and dir/relative paths with a deliverable-like extension
NAMED = re.compile(r"(?<![\w.:/-])((?:/|\./)?(?:[\w\-.]+/)*[\w\-.]+\." + EXT + r")(?![\w/])")

CHECKPOINT = ("Checkpoint: none of the output files named in the task has been created or changed yet. Save a first "
              "complete, valid version of every deliverable now, even a rough one, then keep improving it.")
WRAP = ("Your budget is nearly used up. Stop exploring. Make sure every deliverable exists at the required path with "
        "your best current content (write it now if it does not), then answer with your summary.")
HONEST = " Report only files you actually wrote; say plainly what is missing."
SUBMIT = ("Final submission: {p} has not been written. Reply with only the complete content of {p} in one ```python "
          "code block. It must run as it is. Use the best approach you have, even if it is not finished.")
SAVED = "Note: {p} was saved by the harness at the end of the run ({how}); it has not been run or verified."
OUTPUT_DIR = re.compile(r"(^|/)(outputs?|deliverables?)/")
CODE = re.compile(r"```(?:python|py)?[ \t]*\n(.*?)```", re.S)
SCRATCH = os.environ.get("H_SCRATCH_DIRS", "/tmp /app /root")
AGAIN = ("The model service was interrupted. Check which deliverables already exist, then finish them; save files "
         "before doing anything long.")


MIN_FREE_MB = int(os.environ.get("H_MIN_FREE_MB", "1000") or 0)  # below this, wrap up while files can still be saved
DISK = (" Disk space is nearly full: do not create large files, delete large temporary files you created, and save "
        "the deliverables first.")


def named_paths(task):
  found = []
  for p in NAMED.findall(task):
    # a bare file name is taken only for document types, which tasks usually ask to be produced
    if "/" in p or p.rsplit(".", 1)[1] in ("md", "docx", "xlsx", "pdf", "ifc"):
      found.append(p)
  return sorted(set(found))[:40]


async def say(session, text):
  """Log to the evaluator and to stderr (stderr lines show up in run logs)."""
  print("harness: " + text, file=sys.stderr, flush=True)
  await session.log("harness: " + text)


class Watch:
  """Remembers what the named files looked like at the start, to tell whether any output was written."""

  def __init__(self, session, paths):
    self.session, self.paths, self.before = session, paths, {}

  @classmethod
  async def start(cls, session, task):
    self = cls(session, named_paths(task))
    self.before = await self.state()
    if any(p.endswith(".py") for p in self.paths):
      await self.run("touch /tmp/.h_start")  # scratch programs written after this point can be promoted
    return self

  async def state(self):
    if not self.paths:
      return {}
    cmd = "; ".join(f"stat -c '%s %Y' -- {shlex.quote(p)} 2>/dev/null || echo -" for p in self.paths)
    try:
      r = await self.session.exec(cmd, timeout_sec=20)
    except taskbridge.Cancelled:
      raise
    except Exception:  # best effort
      return {}
    return dict(zip(self.paths, str(r.get("output", "")).split("\n")))

  async def run(self, cmd):
    try:
      return await self.session.exec(cmd, timeout_sec=30)
    except taskbridge.Cancelled:
      raise
    except Exception:  # best effort
      return {}

  async def disk_low(self):
    if not MIN_FREE_MB:
      return False
    out = str((await self.run("df -Pk . | tail -n 1")).get("output", "")).split()
    return len(out) > 3 and out[3].isdigit() and int(out[3]) < MIN_FREE_MB * 1024

  async def stale_programs(self):
    """Requested .py outputs that are missing, or unchanged inside an output folder (a stub nobody replaced)."""
    now = await self.state()
    return [p for p, st in now.items() if p.endswith(".py") and st == self.before.get(p)
            and (st == "-" or OUTPUT_DIR.search(p))]

  async def save_program(self, source, target):
    """Put the program at `source` in place of `target` if it is valid Python."""
    check = (f"python3 -c 'import sys; compile(open(sys.argv[1]).read(), sys.argv[1], \"exec\")' {shlex.quote(source)} "
             f"&& mkdir -p -- \"$(dirname -- {shlex.quote(target)})\" && cp -- {shlex.quote(source)} {shlex.quote(target)}")
    return (await self.run(check)).get("exit_code") == 0

  async def submit_programs(self, agent):
    """For each stale .py output: ask the model for its content once; failing that, promote the newest scratch script.
    Returns notes for the final message."""
    notes = []
    for p in await self.stale_programs():
      how = None
      left = self.session.time_left()
      if agent.messages and (left is None or left > 60):
        keep = len(agent.messages)
        agent.messages.append({"role": "user", "content": SUBMIT.format(p=p)})
        try:
          reply = await agent.complete(tool_choice="none", reserve=0 if left is None else 20, head="")
          blocks = [b for b in CODE.findall(reply.text or "") if b.strip()]
          if blocks:
            await self.session.write_file("/tmp/h_submit.py", max(blocks, key=len))
            if await self.save_program("/tmp/h_submit.py", p):
              how = "program requested from the model"
        except taskbridge.Cancelled:
          raise
        except Exception as e:  # the service may be down: fall through to the scratch scripts
          await self.session.log(f"harness: final submission for {p} failed: {e!r}"[:300])
          del agent.messages[keep:]
      if how is None:
        out = await self.run(
            f"find {SCRATCH} -type f -name '*.py' -newer /tmp/.h_start -size +0 ! -name 'h_submit.py' "
            "-printf '%T@ %p\\n' 2>/dev/null | sort -rn | head -8")
        for line in str(out.get("output", "")).splitlines():
          path = line.partition(" ")[2]
          if path and not path.endswith(p.lstrip("./")) and await self.save_program(path, p):
            how = "copy of the latest working script"
            break
      if how:
        await say(self.session, f"saved a last-resort program ({how})")
        notes.append(SAVED.format(p=p, how=how))
    return notes

  async def nothing_written(self):
    now = await self.state()
    return bool(now) and now == self.before

  async def fallback(self, session, text):
    """Write `text` into requested report files that never appeared (a partial report beats none)."""
    now = await self.state()
    for p, st in now.items():
      ext = p.rsplit(".", 1)[1]
      if st != "-" or self.before.get(p) != "-" or ext not in ("md", "txt", "docx") or not (text or "").strip():
        continue
      body = "DRAFT (the run ended before this document was finished)\n\n" + text
      try:
        if ext in ("md", "txt"):
          await session.write_file(p, body)
        else:
          await session.write_file("/tmp/h_fallback.txt", body)
          code = ("import docx,sys; d=docx.Document(); "
                  "[d.add_paragraph(l) for l in open('/tmp/h_fallback.txt').read().splitlines()]; d.save(sys.argv[1])")
          await session.exec(f"python3 -c {shlex.quote(code)} {shlex.quote(p)}", timeout_sec=60)
        await say(session, f"wrote a fallback draft ({p.rsplit('.', 1)[1]})")
      except taskbridge.Cancelled:
        raise
      except Exception as e:
        await session.log(f"harness: fallback for {p} failed: {e!r}"[:300])


class Robust:
  """Mixin for agent_core.Agent: the two nudges, and an honest wrap-up message."""

  watch = None
  _checked = _wrapped = False
  _total = None

  async def complete(self, tool_choice="auto", reserve=None, head=None):
    if self.watch is not None and tool_choice == "auto" and self.messages and self.messages[-1]["role"] != "assistant":
      await self._nudge()
    return await super().complete(tool_choice, reserve, head)

  async def _nudge(self):
    left = self.session.time_left()
    if self._total is None:
      self._total = left
    work = None if left is None else max(1.0, self._total - self.finish_margin)
    spare = None if left is None else left - self.finish_margin
    turns_left = self.max_turns - self.turns if self.max_turns else None
    wrap = (turns_left is not None and turns_left <= min(WRAP_TURNS, self.max_turns // 4)) or (
        spare is not None and spare <= min(max(WRAP_SEC, work * WRAP_SHARE), work / 2))
    half = (self.max_turns and self.turns >= self.max_turns * CHECKPOINT_SHARE) or (
        spare is not None and (work - spare) >= work * CHECKPOINT_SHARE)
    note = None
    if not self._wrapped and await self.watch.disk_low():
      self._wrapped = self._checked = True
      note = WRAP + DISK
    elif wrap and not self._wrapped:
      self._wrapped = self._checked = True
      note = WRAP
    elif half and not self._checked:
      self._checked = True
      if await self.watch.nothing_written():
        note = CHECKPOINT
    if note:
      await say(self.session, ("checkpoint" if note is CHECKPOINT else "wrap-up" if note is WRAP else "low-disk wrap-up") + " nudge")
      self.messages.append({"role": "user", "content": note})

  async def finish(self, why):
    return await super().finish(why + HONEST if self.watch is not None else why)


async def survive(agent, fresh):
  """Run `agent`; when the model call fails for good, wait and go on instead of crashing."""
  spent, resume = 0, False
  for attempt in range(len(WAITS) + 1):
    try:
      if not resume:
        return await agent.run()
      if agent.messages[-1]["role"] == "user":
        return await agent.loop()
      return await agent.run(resume=AGAIN)
    except taskbridge.Cancelled:
      raise
    except Exception as e:
      await say(agent.session, f"work failed ({type(e).__name__}: {e})"[:300])
      left = agent.session.time_left()
      wait = WAITS[attempt] if attempt < len(WAITS) else None
      if wait is None or spent + wait > RETRY_BUDGET or (left is not None and left - wait < agent.finish_margin):
        break
      spent += wait
      await asyncio.sleep(wait)
      resume = bool(agent.messages)
      if attempt:  # the same conversation failed twice: drop it and continue from the files on disk
        watch, final = agent.watch, agent.session.final_message
        agent = fresh()
        agent.watch, agent.session.final_message = watch, final
        agent.task_extra += "\n\n" + AGAIN
        resume = False
  return agent.session.final_message
