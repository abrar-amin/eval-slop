#!/usr/bin/env python3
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
