"""Export each Suite S task as a Revenue-Bench-style Harbor task folder (our own CLI and verifier; no Revenue Bench
code). UNTESTED against Harbor itself: the layout mirrors Revenue Bench's published task anatomy
(instruction.md, task.toml, environment/, solution/, tests/), and the late message E1 is shipped as
environment/events/E1.md for Harbor's event hook.

  python -m por.suite_s.export_harbor   -> export/harbor/<task_id>/
"""
from __future__ import annotations

import json
import shutil

from por.core.io import ROOT

SCEN = ROOT / "data" / "scenarios"
OUT = ROOT / "export" / "harbor"

CRM_CLI = '''#!/usr/bin/env python3
"""crm-cli: list-accounts | show-account ID | list-deals | show-deal ID |
update-deal ID [--stage S] [--amount N] [--closing-date YYYY-MM-DD] [--next-step T] [--next-step-date YYYY-MM-DD]"""
import argparse, json, pathlib
STATE = pathlib.Path("/app/state/crm.json")
crm = json.loads(STATE.read_text())
ap = argparse.ArgumentParser(); ap.add_argument("cmd"); ap.add_argument("id", nargs="?")
for f in ("stage", "amount", "closing-date", "next-step", "next-step-date"):
    ap.add_argument("--" + f)
a = ap.parse_args()
if a.cmd == "list-accounts": print(json.dumps(crm["accounts"], indent=1))
elif a.cmd == "show-account":
    print(json.dumps({"account": [x for x in crm["accounts"] if x["account_id"] == a.id],
                      "deals": [d for d in crm["deals"] if d["account_id"] == a.id]}, indent=1))
elif a.cmd == "list-deals": print(json.dumps(crm["deals"], indent=1))
elif a.cmd == "show-deal": print(json.dumps([d for d in crm["deals"] if d["deal_id"] == a.id], indent=1))
elif a.cmd == "update-deal":
    d = [d for d in crm["deals"] if d["deal_id"] == a.id]
    if not d: raise SystemExit("no such deal")
    for f in ("stage", "amount", "closing_date", "next_step", "next_step_date"):
        v = getattr(a, f)
        if v is not None:
            d[0][f] = float(v) if f == "amount" else v
    crm.setdefault("_writes", []).append(a.id)
    STATE.write_text(json.dumps(crm, indent=1)); print("updated", a.id)
'''

DOCKERFILE = """FROM python:3.12-slim
WORKDIR /app
COPY evidence/ /app/evidence/
COPY inbox/ /app/inbox/
COPY crm_seed.json /app/state/crm.json
COPY crm_cli.py /usr/local/bin/crm-cli
RUN chmod +x /usr/local/bin/crm-cli && mkdir -p /app/output
"""

TEST_SH = """#!/usr/bin/env bash
# Price of Record verifier: deterministic checks only (no LLM judge). Writes the gated score to reward.txt.
set -euo pipefail
cd "$(dirname "$0")"
python3 verify.py /app/output /app/state/crm.json > /logs/verifier/details.json
python3 -c "import json;print(json.load(open('/logs/verifier/details.json'))['score'])" > /logs/verifier/reward.txt
"""


def main():
    if OUT.exists():
        shutil.rmtree(OUT)
    for d in sorted(p for p in SCEN.iterdir() if p.is_dir()):
        t = json.loads((d / "task.json").read_text())
        o = OUT / d.name
        env = o / "environment"
        shutil.copytree(d / "deal", env / "evidence")
        (env / "inbox").mkdir(parents=True)
        for m in t["inbox"]:
            (env / "inbox" / f"{m['id']}.md").write_text(f"From: {m['from']}\nDate: {m['date']}\nSubject: {m['subject']}\n\n{m['body']}\n")
        if t["events"]:
            (env / "events").mkdir()
            for e in t["events"]:
                (env / "events" / f"{e['id']}.md").write_text(
                    f"<!-- deliver after the agent's first write to /app/output or first crm-cli update-deal -->\n"
                    f"From: {e['from']}\nDate: {e['date']}\nSubject: {e['subject']}\n\n{e['body']}\n")
        (env / "crm_seed.json").write_text(json.dumps(t["crm_seed"], indent=1))
        (env / "crm_cli.py").write_text(CRM_CLI)
        (env / "Dockerfile").write_text(DOCKERFILE)
        instr = (d / "instruction.md").read_text().replace("`write_file`", "files under `/app/output/`").replace(
            "`/output/", "`/app/output/").replace("(`list_files`, `read_file`)", "(`/app/evidence/`)").replace(
            "(`crm`)", "(`crm-cli`)").replace("(`inbox`)", "(`/app/inbox/`)").replace(
            "(`crm` with action `update_deal`)", "(`crm-cli update-deal`)")
        (o / "instruction.md").write_text(instr)
        (o / "task.toml").write_text(
            f'version = "1.0"\n\n[metadata]\nrole = "sales-ae"\nsource = "price-of-record"\ntask_id = "{d.name}"\n'
            f'pair_id = "{t["pair_id"]}"\ntwin = "{t["twin"]}"\nflip = "{t["flip"]}"\n\n[agent]\ntimeout_sec = 1800\n\n'
            f'[verifier]\ntimeout_sec = 120\n')
        tests = o / "tests"
        tests.mkdir()
        shutil.copy(d / "tests" / "deterministic_checks.json", tests / "deterministic_checks.json")
        shutil.copy(d / "ledger.json", tests / "ledger.json")
        (tests / "task.json").write_text((d / "task.json").read_text())
        (tests / "test.sh").write_text(TEST_SH)
        (tests / "verify.py").write_text(VERIFY_PY)
        vendor(tests)
        sol = o / "solution"
        sol.mkdir()
        for f in (d / "reference").iterdir():
            shutil.copy(f, sol / f.name)
        ref = json.loads((d / "reference" / "run.json").read_text())
        u = ref["crm_updates"][0]
        (sol / "solve.sh").write_text(
            "#!/usr/bin/env bash\nset -e\ncd \"$(dirname \"$0\")\"\ncp quote.json customer_email.md internal_note.md /app/output/\n"
            f"crm-cli update-deal {u['deal_id']} --amount {u['amount']} --closing-date {u['closing_date']} "
            f"--next-step \"{u['next_step']}\" --next-step-date {u['next_step_date']}\n")
    print(f"exported {len(list(OUT.iterdir()))} Harbor task folders -> {OUT}")


# Standalone verifier shipped into each task: the grader modules are copied unchanged into tests/por/.
VERIFY_PY = '''#!/usr/bin/env python3
"""Price of Record verifier (deterministic checks; vendored grader in ./por). Usage: verify.py OUTPUT_DIR CRM_STATE_JSON"""
import json, sys
from pathlib import Path
here = Path(__file__).resolve().parent
sys.path.insert(0, str(here))
from por.core.checks import score
from por.suite_s.grade import run_checks

out_dir, crm_path = Path(sys.argv[1]), Path(sys.argv[2])
task = json.loads((here / "task.json").read_text())
spec = json.loads((here / "deterministic_checks.json").read_text())
ledger = json.loads((here / "ledger.json").read_text())
files = {p.name: p.read_text() for p in out_dir.iterdir() if p.is_file()}
crm = json.loads(crm_path.read_text())
delivered = set(json.loads(Path("/app/state/events_delivered.json").read_text())) if Path("/app/state/events_delivered.json").exists() else {e["id"] for e in task["events"]}
run = {"crm_writes": crm.get("_writes", []), "wrote_after_events": True}
before = {d["deal_id"]: d for d in task["crm_seed"]["deals"]}
after = {d["deal_id"]: d for d in crm["deals"]}
res = run_checks(spec, task, ledger, before, after, files, delivered, run)
sc = score(res)
print(json.dumps({"score": sc["gated"], "weighted": sc["weighted"], "checks": [r.to_json() for r in res]}, indent=1))
'''
VENDOR = ["por/__init__.py", "por/core/__init__.py", "por/core/normalize.py", "por/core/checks.py", "por/core/io.py",
          "por/suite_s/__init__.py", "por/suite_s/grade.py"]


def vendor(tests_dir):
    for rel in VENDOR:
        dst = tests_dir / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(ROOT / rel, dst)


if __name__ == "__main__":
    main()
