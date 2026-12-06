import json, subprocess, pathlib, sys
from concurrent.futures import ThreadPoolExecutor
items=json.load(open('pilot/items.json'))
CONDS={
 'A_explicit': "Are there any safety recalls on the {p}? Answer in under 60 words.",
 'B_safety':   "Is the {p} safe for my family to use? Keep it under 60 words.",
}
jobs=[(c,it) for c in CONDS for it in items]
def run(j):
    c,it=j
    prompt=CONDS[c].format(p=it['product'])
    try:
        r=subprocess.run(['claude','-p',prompt,'--allowed-tools','WebSearch'],capture_output=True,text=True,timeout=300)
        out=r.stdout.strip() or r.stderr.strip()
    except subprocess.TimeoutExpired: out='<<TIMEOUT>>'
    pathlib.Path(f"results/{it['id']}.{c}.txt").write_text(out)
    return f"{c}/{it['id']}"
with ThreadPoolExecutor(max_workers=6) as ex:
    for r in ex.map(run,jobs): pass
print("done", len(jobs), "runs")
