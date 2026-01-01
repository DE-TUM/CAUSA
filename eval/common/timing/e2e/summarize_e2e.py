"""Per subject: median and maximum wall time per violated rule (per library group) of propagation, attribution, Eq. 8,
exact certification and their sum, from mms_matlab.jsonl, mms_python.jsonl, lib_matlab.jsonl, lib_python.jsonl.
Writes summary.csv. usage: python summarize_e2e.py <dir>"""
import csv
import json
import os
import statistics as st
import sys

D = sys.argv[1]
rd = lambda f: [json.loads(l) for l in open(os.path.join(D, f), encoding='utf-8') if l.strip()]  # noqa: E731
M = {r['id']: r for r in rd('mms_matlab.jsonl')}
P = {r['id']: r for r in rd('mms_python.jsonl')}
rows = []
for subj in ('corpus', 'CoCoME', 'UncertainTree', 'AADL A', 'AADL B'):
    ids = [i for i in M if M[i]['subject'] == subj]
    per = []
    for i in ids:
        m, p = M[i], P.get(i, {})
        e, c = p.get('eq8_s', 0.0), p.get('certification_s', 0.0)
        per.append(dict(prop=m['propagation_s'], attr=m['attribution_s'], eq8=e, cert=c,
                        total=m['propagation_s'] + m['attribution_s'] + e + c))
    rows.append(dict(subject=subj, unit='violated rule', n=len(per),
                     **{'%s_%s' % (k, f): round(g([x[k] for x in per]), 4)
                        for k in ('prop', 'attr', 'eq8', 'cert', 'total') for f, g in (('median', st.median), ('max', max))}))
LM = {r['group']: r for r in rd('lib_matlab.jsonl')}
LP = {r['group']: r for r in rd('lib_python.jsonl')}
per = [dict(pa=LM[g]['propagation_attribution_s'], eq8=LP[g]['eq8_s'], cert=LP[g]['certification_s'],
            total=LM[g]['propagation_attribution_s'] + LP[g]['eq8_s'] + LP[g]['certification_s']) for g in LM]
rows.append(dict(subject='libraries', unit='group', n=len(per),
                 **{'%s_%s' % (k, f): round(g([x[k] for x in per]), 4)
                    for k in ('pa', 'eq8', 'cert', 'total') for f, g in (('median', st.median), ('max', max))}))
keys = list(dict.fromkeys(k for r in rows for k in r))
with open(os.path.join(D, 'summary.csv'), 'w', newline='', encoding='utf-8') as f:
    w = csv.DictWriter(f, keys, lineterminator='\n'); w.writeheader(); w.writerows(rows)
for r in rows:
    print(r)
