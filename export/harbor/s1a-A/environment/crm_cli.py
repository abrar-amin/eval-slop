#!/usr/bin/env python3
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
