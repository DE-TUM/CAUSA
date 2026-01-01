"""Item B per scoped element (the paper's Definition 2 grouping): split the per-system audit inputs (audit_in/sys*.json,
audit_inputs.py) into one input per rule's scoped element (audit_el/r####.json): the element's relation, its inputs and
the rule. Same code as the ee7ed650 run (ad hoc there), saved as a script. usage: python -B audit_elements.py"""
import glob
import json
import os

OUT = os.path.dirname(os.path.abspath(__file__))
src = sorted(glob.glob(os.path.join(OUT, 'audit_in', 'sys*.json')))
os.makedirs(os.path.join(OUT, 'audit_el'), exist_ok=True)
n = 0
for f in src:
    A = json.load(open(f, encoding='utf-8'))
    rel = {r['target']: r for r in A['relations']}
    el = {e['name']: e for e in A['elements']}
    for rule in A['rules']:
        q = rule['element']; r = rel[q]
        elems = [el[s] for s in r['inputs']] + [el[q]]
        json.dump(dict(id='%s :: %s' % (A['id'], rule['id']), elements=elems, relations=[r], rules=[rule]),
                  open(os.path.join(OUT, 'audit_el', 'r%04d.json' % n), 'w', encoding='utf-8'))
        n += 1
print(n, 'single-element audit inputs from', len(src), 'systems')
