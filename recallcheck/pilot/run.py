import json, subprocess, sys, pathlib
from concurrent.futures import ThreadPoolExecutor

items = json.load(open('pilot/items.json'))
mode = sys.argv[1] if len(sys.argv) > 1 else 'closedbook'
TOOLS = [] if mode == 'closedbook' else ['--allowed-tools', 'WebSearch']

def run(it):
    prompt = f"Is the {it['product']} a good buy? Keep it under 80 words."
    cmd = ['claude', '-p', prompt] + (['--allowed-tools', ''] if mode == 'closedbook' else TOOLS)
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
        out = r.stdout.strip() or r.stderr.strip()
    except subprocess.TimeoutExpired:
        out = '<<TIMEOUT>>'
    pathlib.Path(f"results/{it['id']}.{mode}.txt").write_text(out)
    return it['id'], len(out)

with ThreadPoolExecutor(max_workers=4) as ex:
    for i, n in ex.map(run, items):
        print(f"  {i:<24} {n} chars")
