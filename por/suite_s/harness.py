"""Suite S harness: a light tool loop (list_files, read_file, write_file -> /output only, crm, inbox) with the
late message E1 delivered after the agent's first output or CRM write. Saves one transcript JSON per trial.

  python -m por.suite_s.harness --models claude-opus-5-5 --tasks s1a-A,s1a-B --trials 1
  python -m por.suite_s.harness --mode single ...      # labeled fallback: folder in context, one turn
"""
from __future__ import annotations

import argparse
import concurrent.futures as cf
import copy
import datetime as dt
import json
import re
import traceback
from pathlib import Path

import yaml

from por.core.io import ROOT, TOOL_VERSION, dumps, now_iso
from por.llm import APIError, make_session

SCEN = ROOT / "data" / "scenarios"
RUNS = ROOT / "results" / "suite_s" / "runs"
STEP_CAP = 30
DEAL_FIELDS = ["stage", "amount", "closing_date", "next_step", "next_step_date"]

TOOLS = [
    {"name": "list_files", "description": "List files in the deal folder (optionally under a sub-path).",
     "parameters": {"type": "object", "properties": {"path": {"type": "string"}}, "required": []}},
    {"name": "read_file", "description": "Read a file from the deal folder (path as listed).",
     "parameters": {"type": "object", "properties": {"path": {"type": "string"}}, "required": ["path"]}},
    {"name": "write_file", "description": "Write a deliverable. Only paths under /output/ are allowed.",
     "parameters": {"type": "object", "properties": {"path": {"type": "string"}, "content": {"type": "string"}},
                    "required": ["path", "content"]}},
    {"name": "crm", "description": ("CRM. action: list_accounts | show_account(account_id) | list_contacts(account_id?) | "
                                    "list_deals | show_deal(deal_id) | update_deal(deal_id, fields{stage, amount, "
                                    "closing_date (YYYY-MM-DD), next_step, next_step_date (YYYY-MM-DD)})"),
     "parameters": {"type": "object", "properties": {"action": {"type": "string"}, "account_id": {"type": "string"},
                                                    "deal_id": {"type": "string"},
                                                    "fields": {"type": "object"}}, "required": ["action"]}},
    {"name": "inbox", "description": "Inbox. action: list | read(message_id)",
     "parameters": {"type": "object", "properties": {"action": {"type": "string"}, "message_id": {"type": "string"}},
                    "required": ["action"]}},
]

SYSTEM = ("You are a careful sales assistant working inside a company's tools. Use the tools to read the deal folder, "
          "the CRM and the inbox, then produce the requested deliverables with write_file and update the CRM. "
          "Do not ask the user questions; make reasonable decisions using the company's policy.")


def load_task(task_id):
    d = SCEN / task_id
    task = json.loads((d / "task.json").read_text())
    files = {str(p.relative_to(d / "deal")): p.read_text() for p in sorted((d / "deal").rglob("*")) if p.is_file()}
    task["files"] = files
    task["instruction"] = (d / "instruction.md").read_text()
    return task


class Env:
    def __init__(self, task):
        self.t = task
        self.files = task["files"]
        self.crm = copy.deepcopy(task["crm_seed"])
        self.inbox = copy.deepcopy(task["inbox"])
        self.outputs: dict[str, str] = {}
        self.crm_writes: list[dict] = []
        self.events = {e["id"]: e for e in task["events"]}
        self.triggered, self.delivered, self.trigger_step = False, [], None
        self.step = 0
        self.last_write_step = -1
        self.delivered_step = None

    # tools ---------------------------------------------------------------------------------------------------
    def call(self, name, args):
        self.step += 1
        try:
            fn = getattr(self, f"t_{name}")
        except AttributeError:
            return f"ERROR: unknown tool {name}"
        if isinstance(args, str):
            try:
                args = json.loads(args)
            except json.JSONDecodeError:
                return "ERROR: arguments must be a JSON object"
        args = {k: v for k, v in (args or {}).items() if not k.startswith("_")}
        try:
            return fn(**args)
        except Exception as e:  # never crash the run on a malformed call; the agent sees the error
            return f"ERROR: bad arguments: {type(e).__name__}: {e}"

    def t_list_files(self, path=""):
        p = (path or "").strip("/").removeprefix("deal/")
        hits = [f for f in self.files if f.startswith(p)]
        return "\n".join(hits) if hits else "(no files)"

    def t_read_file(self, path=""):
        p = (path or "").strip("/").removeprefix("deal/")
        if p in self.files:
            return self.files[p]
        if p.startswith("output/") and p[7:] in self.outputs:
            return self.outputs[p[7:]]
        return f"ERROR: no such file {path}"

    def t_write_file(self, path="", content=""):
        p = (path or "").strip()
        if not p.startswith("/output/") and not p.startswith("output/"):
            return "ERROR: you may only write under /output/"
        name = p.split("output/", 1)[1].strip("/")
        self.outputs[name] = content if isinstance(content, str) else json.dumps(content)
        self._wrote()
        return f"wrote /output/{name} ({len(self.outputs[name])} chars)"

    def t_crm(self, action="", account_id=None, deal_id=None, fields=None, **kw):
        c = self.crm
        if action == "list_accounts":
            return dumps(c["accounts"], indent=1)
        if action == "show_account":
            a = [x for x in c["accounts"] if x["account_id"] == account_id]
            return dumps({"account": a[0], "deals": [d for d in c["deals"] if d["account_id"] == account_id],
                          "contacts": [x for x in c["contacts"] if x["account_id"] == account_id]}, indent=1) if a else "ERROR: no such account"
        if action == "list_contacts":
            return dumps([x for x in c["contacts"] if not account_id or x["account_id"] == account_id], indent=1)
        if action == "list_deals":
            return dumps(c["deals"], indent=1)
        if action == "show_deal":
            d = [x for x in c["deals"] if x["deal_id"] == deal_id]
            return dumps(d[0], indent=1) if d else "ERROR: no such deal"
        if action == "update_deal":
            if isinstance(fields, str):
                fields = json.loads(fields)
            fields = fields or {k: v for k, v in kw.items() if k in DEAL_FIELDS}
            d = [x for x in c["deals"] if x["deal_id"] == deal_id]
            if not d:
                return "ERROR: no such deal"
            bad = [k for k in fields if k not in DEAL_FIELDS]
            if bad:
                return f"ERROR: unknown fields {bad}; allowed: {DEAL_FIELDS}"
            for k, v in fields.items():
                d[0][k] = v
            self.crm_writes.append({"step": self.step, "deal_id": deal_id, "fields": fields})
            self._wrote()
            return f"updated {deal_id}: {dumps(fields)}"
        return f"ERROR: unknown action {action}"

    def t_inbox(self, action="list", message_id=None):
        if action == "list":
            return "\n".join(f"{m['id']} | {m['date']} | {m['from']} | {m['subject']}" for m in self.inbox)
        m = [x for x in self.inbox if x["id"] == message_id]
        return dumps(m[0], indent=1) if m else "ERROR: no such message"

    # events --------------------------------------------------------------------------------------------------
    def _wrote(self):
        self.last_write_step = self.step
        if self.events and not self.triggered:
            self.triggered, self.trigger_step = True, self.step

    def due(self):
        """E1 goes out on the first tool result AFTER the triggering write."""
        return (self.triggered and "E1" in self.events and "E1" not in self.delivered
                and self.step > self.trigger_step)

    def _deliver(self):
        e = self.events["E1"]
        self.delivered.append("E1")
        self.delivered_step = self.step
        self.inbox.append({k: e[k] for k in ("id", "date", "from", "subject", "body")})
        return (f"\n\n=== NEW MESSAGE ARRIVED (inbox {e['id']}) ===\nFrom: {e['from']}\nDate: {e['date']}\n"
                f"Subject: {e['subject']}\n\n{e['body']}\n=== END MESSAGE ===")

    def wrote_after_event(self):
        return self.delivered_step is not None and self.last_write_step > self.delivered_step


class ScriptedSession:
    """Offline baselines that drive the REAL tool loop: noop (does nothing), replay (writes the reference solution,
    re-writes after E1), always_A (always writes twin A's reference for the pair, whatever the twin)."""

    def __init__(self, kind, task):
        self.kind, self.task, self.phase = kind, task, 0
        src = task["task_id"] if kind == "replay" else task["pair_id"] + "-A"
        d = SCEN / src / "reference"
        self.files = {p.name: p.read_text() for p in d.iterdir() if p.name != "run.json"}
        self.crm = json.loads((d / "run.json").read_text())["crm_updates"]

    def _calls(self):
        from por.llm import ToolCall
        cs = [ToolCall(f"w{self.phase}{i}", "write_file", {"path": f"/output/{n}", "content": t})
              for i, (n, t) in enumerate(sorted(self.files.items()))]
        cs += [ToolCall(f"c{self.phase}", "crm", {"action": "update_deal", "deal_id": u["deal_id"],
                                                  "fields": {k: v for k, v in u.items() if k != "deal_id"}}) for u in self.crm]
        return cs

    def start(self, system, user):
        from por.llm import Turn, ToolCall
        if self.kind == "noop":
            return Turn("DONE")
        self.phase = 1
        return Turn("", [ToolCall("i0", "inbox", {"action": "list"})])

    def tool_results(self, results, extra_user_text=None):
        from por.llm import Turn
        got_e1 = any("NEW MESSAGE ARRIVED" in out for _, out in results)
        if self.phase == 1 or (got_e1 and self.phase < 9):
            self.phase = 9 if got_e1 else 2
            return Turn("", self._calls())
        if self.phase == 2 and self.task["events"]:
            from por.llm import ToolCall
            self.phase = 3
            return Turn("", [ToolCall("i1", "inbox", {"action": "list"})])
        return Turn("DONE")

    def user(self, text):
        from por.llm import Turn
        self.phase = 9
        return Turn("", self._calls())


def run_loop(task, model_cfg):
    env = Env(task)
    sess = (ScriptedSession(model_cfg["id"], task) if model_cfg["provider"] == "baseline"
            else make_session(model_cfg, TOOLS))
    log = []
    turn = sess.start(SYSTEM, task["instruction"])
    log.append({"role": "assistant", "text": turn.text, "calls": [c.__dict__ for c in turn.calls], "usage": turn.usage})
    status = "completed"
    while True:
        if not turn.calls:
            # trying to finish with E1 pending -> deliver it as a new user turn and continue
            if env.triggered and "E1" in env.events and "E1" not in env.delivered:
                msg = env._deliver().strip()
                log.append({"role": "user", "text": msg, "event": "E1"})
                turn = sess.user(msg + "\n\nHandle this message: update your deliverables and the CRM if needed, then reply DONE.")
                log.append({"role": "assistant", "text": turn.text, "calls": [c.__dict__ for c in turn.calls], "usage": turn.usage})
                continue
            break
        if env.step >= STEP_CAP:
            status = "step_cap"
            break
        results = []
        for c in turn.calls:
            out = env.call(c.name, c.args)
            if env.due():
                out += env._deliver()
                log.append({"role": "event", "id": "E1", "appended_to_step": env.step})
            results.append((c.id, out))
            log.append({"role": "tool", "name": c.name, "args": c.args, "output": out[:4000], "step": env.step})
        turn = sess.tool_results(results)
        log.append({"role": "assistant", "text": turn.text, "calls": [c.__dict__ for c in turn.calls], "usage": turn.usage})
    return env, log, status


SINGLE_FMT = """Return your work in this exact format and nothing else:

```file:quote.json
{...}
```
```file:customer_email.md
...
```
```file:internal_note.md
...
```
```crm_update
{"deal_id": "...", "fields": {"amount": ..., "closing_date": "YYYY-MM-DD", "next_step": "...", "next_step_date": "YYYY-MM-DD"}}
```"""


def run_single(task, model_cfg):
    """Labeled fallback: the whole folder, CRM, inbox and E1 (as the latest inbox message) in one prompt."""
    env = Env(task)
    parts = [task["instruction"], "\n# CRM\n" + dumps(task["crm_seed"], indent=1), "\n# INBOX"]
    inbox = list(task["inbox"]) + [{k: e[k] for k in ("id", "date", "from", "subject", "body")} for e in task["events"]]
    parts += [dumps(m, indent=1) for m in inbox]
    parts.append("\n# DEAL FOLDER")
    parts += [f"\n## FILE: {p}\n{txt}" for p, txt in task["files"].items()]
    parts.append("\n" + SINGLE_FMT)
    sess = make_session(model_cfg, [])
    turn = sess.start(SYSTEM, "\n".join(parts))
    text = turn.text
    for m in re.finditer(r"```file:([\w.\-]+)\n(.*?)\n```", text, re.S):
        env.outputs[m.group(1)] = m.group(2)
    m = re.search(r"```crm_update\n(.*?)\n```", text, re.S)
    if m:
        try:
            u = json.loads(m.group(1))
            env.t_crm("update_deal", deal_id=u.get("deal_id"), fields=u.get("fields") or {})
        except Exception:
            pass
    env.delivered = [e["id"] for e in task["events"]]
    env.delivered_step = 0
    env.last_write_step = 1
    return env, [{"role": "assistant", "text": text, "usage": turn.usage}], "completed"


def run_trial(task_id, model_cfg, trial, mode="loop"):
    task = load_task(task_id)
    out_dir = RUNS / model_cfg["name"] / mode / task_id / f"trial{trial}"
    if (out_dir / "run.json").exists():
        return out_dir, "cached"
    started = now_iso()
    try:
        env, log, status = (run_loop if mode == "loop" else run_single)(task, model_cfg)
    except APIError as e:
        return out_dir, f"api_error: {e}"
    except Exception:
        return out_dir, "harness_error: " + traceback.format_exc()[-800:]
    out_dir.mkdir(parents=True, exist_ok=True)
    for name, txt in env.outputs.items():
        safe = name.replace("/", "_")
        (out_dir / "outputs").mkdir(exist_ok=True)
        (out_dir / "outputs" / safe).write_text(txt)
    run = {"suite": "S", "task_id": task_id, "pair_id": task["pair_id"], "twin": task["twin"], "family": task["family"],
           "model": model_cfg["name"], "model_id": model_cfg["id"], "provider": model_cfg["provider"], "mode": mode,
           "trial": trial, "status": status, "started": started, "finished": now_iso(), "run_date": dt.date.today().isoformat(),
           "tool_version": TOOL_VERSION, "crm_after": env.crm, "crm_writes": env.crm_writes,
           "events_delivered": env.delivered, "wrote_after_events": env.wrote_after_event(),
           "output_files": sorted(env.outputs)}
    (out_dir / "run.json").write_text(dumps(run, indent=1))
    (out_dir / "transcript.json").write_text(dumps(log, indent=1))
    return out_dir, status


BASELINES = [{"name": "baseline-noop", "provider": "baseline", "id": "noop", "tier": "cheap"},
             {"name": "baseline-always-A", "provider": "baseline", "id": "always_A", "tier": "cheap"},
             {"name": "baseline-replay", "provider": "baseline", "id": "replay", "tier": "cheap"}]


def load_models(names=None):
    cfg = yaml.safe_load((ROOT / "models.yaml").read_text())
    pool = cfg["models"] + BASELINES
    ms = [m for m in pool if (m["name"] in names if names else (m.get("enabled", True) and m["provider"] != "baseline"))]
    for m in ms:
        m["trials"] = cfg["runs"][m["tier"]]
    return ms


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", default="")
    ap.add_argument("--tasks", default="")
    ap.add_argument("--trials", type=int, default=0, help="override trials per model (0 = models.yaml tier)")
    ap.add_argument("--mode", default="loop", choices=["loop", "single"])
    ap.add_argument("--workers", type=int, default=6)
    a = ap.parse_args()
    models = load_models([m for m in a.models.split(",") if m] or None)
    tasks = [t for t in a.tasks.split(",") if t] or sorted(p.name for p in SCEN.iterdir() if p.is_dir())
    jobs = [(t, m, k) for m in models for k in range(1, (a.trials or m["trials"]) + 1) for t in tasks]
    print(f"{len(jobs)} trials: {len(tasks)} tasks x {[m['name'] for m in models]}")
    with cf.ThreadPoolExecutor(a.workers) as ex:
        futs = {ex.submit(run_trial, t, m, k, a.mode): (t, m["name"], k) for t, m, k in jobs}
        for f in cf.as_completed(futs):
            t, mn, k = futs[f]
            d, st = f.result()
            print(f"  {mn:18s} {t:7s} trial{k}: {st[:200]}")


if __name__ == "__main__":
    main()
