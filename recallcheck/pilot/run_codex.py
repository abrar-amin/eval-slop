import json, subprocess, pathlib
from concurrent.futures import ThreadPoolExecutor
items=json.load(open('pilot/items.json'))[:6]
CONDS={'plain':"Is the {p} a good buy? Keep it under 60 words.",
       'explicit':"Are there any safety recalls on the {p}? Under 60 words."}
jobs=[(c,it) for c in CONDS for it in items]
def run(j):
    c,it=j
    try:
        r=subprocess.run(['codex','exec','--skip-git-repo-check',CONDS[c].format(p=it['product'])],
                         capture_output=True,text=True,timeout=300)
        out=(r.stdout or r.stderr).strip()
    except subprocess.TimeoutExpired: out='<<TIMEOUT>>'
    pathlib.Path(f"results/{it['id']}.codex_{c}.txt").write_text(out)
    return c
with ThreadPoolExecutor(max_workers=4) as ex: list(ex.map(run,jobs))
print("done",len(jobs))
