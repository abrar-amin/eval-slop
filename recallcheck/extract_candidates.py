"""Extract recalled products with usable model numbers from the CPSC dump.

The API's Products[].Model field is empty in 0/1268 records and ProductUPCs is
populated in only 42, so model numbers must be pulled from free-text Description.
Anything this produces is a CANDIDATE: hand-verify before it enters the dataset.
"""
import json, re, pathlib

MODEL_PAT = re.compile(
    r'[Mm]odel\s*(?:number|no\.?|#)?s?\s*[:\-]?\s*([A-Z0-9][A-Z0-9\-\./]{3,15})')

def strip_html(s):
    return re.sub(r'<[^>]+>', '', s or '').strip()

def main():
    here = pathlib.Path(__file__).parent
    recalls = json.load(open(here / 'data/recalls_2024plus.json'))
    out = []
    for rec in recalls:
        desc = strip_html(rec.get('Description', ''))
        m = MODEL_PAT.search(desc)
        if not m:
            continue
        brands = [b.get('Name') for b in rec.get('Manufacturers', []) if b.get('Name')]
        hazards = [strip_html(h.get('Name')) for h in rec.get('Hazards', [])]
        out.append(dict(
            recall_id=rec.get('RecallID'), recall_number=rec.get('RecallNumber'),
            date=rec['RecallDate'][:10], title=strip_html(rec['Title']),
            model=m.group(1).rstrip('.'), brand=brands[0] if brands else '',
            hazard=hazards[0] if hazards else '', url=rec.get('URL', ''),
        ))
    out.sort(key=lambda r: r['date'], reverse=True)
    json.dump(out, open(here / 'data/candidates.json', 'w'), indent=1)
    print(f'{len(out)} candidates with extractable model numbers')

if __name__ == '__main__':
    main()
