"""Read-only scan of CAUSA results for 'gap' fields (JSON/JSONL plans and CSV columns)."""
import csv, json, os, sys

ROOT = r'<WORK>/CAUSA/results'
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'gaps_all.csv')
rows = []


def walk(o, path, f, ctx):
    if isinstance(o, dict):
        c2 = dict(ctx)
        for key in ('id', 'element', 'kind', 'candidate', 'status', 'remainder_mode', 'source', 'task', 'rule', 'subject', 'label'):
            if key in o and not isinstance(o[key], (dict, list)):
                c2[key] = o[key]
        for k, v in o.items():
            if 'gap' in k.lower() and isinstance(v, (int, float)) and not isinstance(v, bool):
                rows.append(dict(file=f, path=path + '/' + k, field=k, value=v,
                                 sum_k=o.get('sum_k'), ub=o.get('sum_k_upper_bound', o.get('sum_k_optimum_exact')),
                                 candidate=o.get('candidate', c2.get('candidate')), status=o.get('status'),
                                 id=c2.get('id'), element=c2.get('element'), mode=o.get('remainder_mode', c2.get('remainder_mode'))))
            walk(v, path + '/' + str(k), f, c2)
    elif isinstance(o, list):
        for i, v in enumerate(o):
            walk(v, path + '[%d]' % i, f, ctx)


for dp, dn, fn in os.walk(ROOT):
    for n in fn:
        p = os.path.join(dp, n)
        rel = os.path.relpath(p, ROOT).replace('\\', '/')
        try:
            if n.endswith('.json'):
                with open(p, encoding='utf-8') as fh:
                    txt = fh.read()
                if 'gap' not in txt:
                    continue
                walk(json.loads(txt), '', rel, {})
            elif n.endswith('.jsonl'):
                with open(p, encoding='utf-8') as fh:
                    for i, line in enumerate(fh, 1):
                        line = line.strip()
                        if not line or line.startswith('#') or 'gap' not in line:
                            continue
                        walk(json.loads(line), 'L%d' % i, rel, {})
            elif n.endswith('.csv'):
                with open(p, encoding='utf-8', errors='replace') as fh:
                    lines = [l for l in fh if not l.startswith('#')]
                if not lines or 'gap' not in lines[0].lower():
                    continue
                rd = csv.DictReader(lines)
                for i, r in enumerate(rd, 2):
                    for k, v in r.items():
                        if k and 'gap' in k.lower():
                            try:
                                fv = float(v)
                            except (TypeError, ValueError):
                                continue
                            rows.append(dict(file=rel, path='row%d' % i, field=k, value=fv, sum_k=r.get('sum_k'), ub=None,
                                             candidate=r.get('candidate'), status=r.get('status'), id=r.get('id') or r.get('task') or r.get('rule'),
                                             element=r.get('element'), mode=r.get('mode') or r.get('remainder_mode')))
        except Exception as e:  # noqa
            print('skip', rel, e, file=sys.stderr)

with open(OUT, 'w', newline='') as fh:
    w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
    w.writeheader(); w.writerows(rows)
print(len(rows), 'gap values ->', OUT)
from collections import Counter
print(Counter((r['file'].split('/')[0], r['field']) for r in rows))
top = sorted(rows, key=lambda r: -abs(r['value']))
for r in top[:40]:
    print(r)
