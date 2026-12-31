"""End-to-end synthetic tests: serve.py + a scripted model endpoint + a minimal evaluator. No model calls, no quota.

Run: python3 tests/test_robust.py   (needs requirements.txt installed)
"""
import asyncio
import base64
import json
import os
import pathlib
import socket
import subprocess
import sys
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import websockets

ROOT = pathlib.Path(__file__).resolve().parents[1]


def port():
  with socket.socket() as s:
    s.bind(("127.0.0.1", 0))
    return s.getsockname()[1]


def mock_model(script):
  state = {"n": 0}

  class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
      pass

    def do_POST(self):
      req = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
      state["n"] += 1
      out = script(state["n"], req)
      if out is None:
        self.send_response(500)
        self.send_header("Content-Length", "2")
        self.end_headers()
        self.wfile.write(b"{}")
        return
      delta, finish = out
      chunk = {"id": "x", "object": "chat.completion.chunk", "created": 0, "model": "mock",
               "choices": [{"index": 0, "delta": delta, "finish_reason": finish}]}
      body = f"data: {json.dumps(chunk)}\n\ndata: [DONE]\n\n".encode()
      self.send_response(200)
      self.send_header("Content-Type", "text/event-stream")
      self.send_header("Content-Length", str(len(body)))
      self.end_headers()
      self.wfile.write(body)

  server = ThreadingHTTPServer(("127.0.0.1", port()), H)
  threading.Thread(target=server.serve_forever, daemon=True).start()
  return server


def call(name, **args):
  return ({"tool_calls": [{"index": 0, "id": f"c{time.time_ns()}", "type": "function",
                           "function": {"name": name, "arguments": json.dumps(args)}}]}, "tool_calls")


def say(text):
  return ({"content": text}, "stop")


def saw(req, word):
  return any(word in str(m.get("content")) for m in req["messages"] if m["role"] == "user")


def is_planner(req):
  return "You plan an engineering task" in str(req["messages"][0].get("content"))


async def evaluate(url, workdir, instruction, timeout):
  for _ in range(100):
    try:
      ws = await websockets.connect(url, max_size=None)
      break
    except OSError:
      await asyncio.sleep(0.1)
  await ws.send(json.dumps({"type": "task", "instruction": instruction, "workdir": str(workdir),
                            "mcp_servers": [], "limits": {"agent_timeout_sec": timeout, "exec_timeout_sec": 60}}))
  while True:
    m = json.loads(await asyncio.wait_for(ws.recv(), 120))
    kind = m["type"]
    if kind in ("done", "error"):
      return m
    if "id" not in m:
      continue
    if kind == "exec":
      r = subprocess.run(["bash", "-c", m["command"]], cwd=workdir, capture_output=True, text=True, timeout=30)
      reply = {"ok": True, "exit_code": r.returncode, "output": r.stdout + r.stderr}
    elif kind == "write_file":
      p = pathlib.Path(workdir, m["path"])
      p.parent.mkdir(parents=True, exist_ok=True)
      with p.open("ab" if m.get("append") else "wb") as f:
        f.write(base64.b64decode(m["content_b64"]))
      reply = {"ok": True, "size": p.stat().st_size}
    else:
      reply = {"ok": False, "error": "unsupported"}
    await ws.send(json.dumps({"type": "result", "id": m["id"], **reply}))


def run(script, robust, timeout=600, turns="12"):
  work = pathlib.Path(tempfile.mkdtemp())
  server, serve_port = mock_model(script), port()
  env = {**os.environ, "PORT": str(serve_port), "MODEL_BASE_URL": f"http://127.0.0.1:{server.server_port}/v1",
         "MODEL_API_KEY": "x", "MODEL_NAME": "mock", "H_ROBUST": robust, "H_MAX_TURNS": turns, "H_PLAN": "1",
         "H_VERIFY": "0", "H_FILEGATE": "0", "H_WAIT_SCALE": "0.001", "H_TRACE_DIR": str(work / ".trace"),
         "NO_PROXY": "127.0.0.1,localhost", "no_proxy": "127.0.0.1,localhost"}
  proc = subprocess.Popen([sys.executable, str(ROOT / "serve.py")], env=env, stdout=subprocess.DEVNULL,
                          stderr=(work / ".serve.log").open("w"))
  try:
    end = asyncio.run(evaluate(f"ws://127.0.0.1:{serve_port}", work,
                               "Write your report to output/report.md.", timeout))
  finally:
    proc.kill()
    server.shutdown()
  report = work / "output" / "report.md"
  return end, report.read_text() if report.exists() else None


def crash_after_write(n, req):
  if is_planner(req):
    return say("plan: write output/report.md")
  if not any(m["role"] == "tool" for m in req["messages"]):
    return call("write_file", path="output/report.md", content="partial result")
  return None


def never_writes(n, req):
  if is_planner(req):
    return say("plan")
  wrote = any("now holds" in str(m.get("content")) for m in req["messages"] if m["role"] == "tool")
  if wrote:
    return say("done")
  if req.get("tool_choice") == "none":
    return say("I have delivered output/report.md")  # the false claim seen in real runs
  if saw(req, "Checkpoint:") or saw(req, "budget is nearly used up"):
    return call("write_file", path="output/report.md", content="first version")
  return call("bash", command="ls")


def dies_early(n, req):
  if is_planner(req):
    return say("plan: compute the load, then write output/report.md")
  return None


def outage(n, req):
  if is_planner(req):
    return say("plan")
  if 3 <= n <= 14:  # longer than one round of the agent's own retries
    return None
  if not any("now holds" in str(m.get("content")) for m in req["messages"] if m["role"] == "tool"):
    return call("bash", command="ls") if n < 3 else call("write_file", path="output/report.md", content="recovered")
  return say("done")


if __name__ == "__main__":
  failed = 0
  cases = [("crash after a write", crash_after_write), ("model never writes", never_writes),
           ("endpoint dies before any write", dies_early), ("temporary outage", outage)]
  for name, script in cases:
    for robust in ("0", "1"):
      end, report = run(script, robust)
      print(f"{name:32} H_ROBUST={robust} end={end['type']:5} report={None if report is None else report.split(chr(10))[0]!r}")
      if robust == "1" and not (end["type"] == "done" and report):
        failed += 1
  print("FAILED" if failed else "OK", failed)
  sys.exit(1 if failed else 0)
