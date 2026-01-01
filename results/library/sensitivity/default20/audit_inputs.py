"""Item B: audit inputs (fixture schema of subjects/fixtures/audit/README.md) for the library rules, one file per
system: sources (band true), ruled quantities (band false) with one physical relation each in the sources (affine with
exact coefficients and offset, or nonlinear), and one rule per ruled quantity: mag on the arriving reading, eps = the
rule's bound half-width (run_full_requirements.csv, frozen rules.csv). usage: python -B audit_inputs.py"""
import csv
import json
import os
import re

import sympy as sp

OUT = os.path.dirname(os.path.abspath(__file__))
D = os.path.join(OUT, 'audit_in')
os.makedirs(D, exist_ok=True)
Q = json.load(open(os.path.join(OUT, 'quantities.json'), encoding='utf-8'))['quantities']
req = {(r['library'], r['system_key'], r['quantity']): r
       for r in csv.DictReader(l for l in open(os.path.join(OUT, 'run_full_requirements.csv'), encoding='utf-8') if not l.startswith('#'))}
safe = lambda s: re.sub(r'[^A-Za-z0-9_]', '_', s)  # noqa: E731
by = {}
for x in Q:
    r = req[(x['library'], x['system_key'], x['quantity'])]
    if not r['rule_id']:
        continue
    by.setdefault((x['library'], x['system_key']), []).append((x, r))
n_rules = 0
index = []
for (L, key), xs in sorted(by.items()):
    elems, rels, rules, seen = [], [], [], set()
    for x, r in xs:
        for s in x['sources']:
            if s not in seen:
                seen.add(s); elems.append(dict(name=safe(s), band=True, value=None))
    for i, (x, r) in enumerate(xs):
        qn = 'q__' + safe(x['quantity'])
        elems.append(dict(name=qn, band=False, value=None))
        syms = {s: sp.Symbol(s) for s in x['symbol_map']}
        f = sp.sympify(x['closed_form'], locals=syms)
        inputs = [safe(x['symbol_map'][s]) for s in sorted(x['symbol_map'])]
        if x['linear']:
            coeffs = [float(sp.diff(f, syms[s])) for s in sorted(x['symbol_map'])]
            offset = float(f.subs({syms[s]: 0 for s in syms}))
            rels.append(dict(id='R%d' % (i + 1), kind='physical', target=qn, inputs=inputs, form='affine', coeffs=coeffs, offset=offset))
        else:
            rels.append(dict(id='R%d' % (i + 1), kind='physical', target=qn, inputs=inputs, form='nonlinear'))
        rules.append(dict(id='%s__%s' % (r['rule_id'], safe(x['quantity'])), element=qn,
                          phi=dict(op='mag', k='arr', eps=float(r['bound_halfwidth']))))
    n_rules += len(rules)
    fn = 'sys%03d.json' % len(index)
    json.dump(dict(id='%s/%s' % (L, key), elements=elems, relations=rels, rules=rules), open(os.path.join(D, fn), 'w', encoding='utf-8'), indent=1)
    index.append(fn)
print('%d systems, %d rules written to %s' % (len(index), n_rules, D))
