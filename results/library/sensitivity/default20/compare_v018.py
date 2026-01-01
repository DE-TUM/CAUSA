"""Item 3: side-by-side, LibraryCorpus ee7ed650 (scratchpad/mqa) vs 3e5ed1fa (scratchpad/mqa/v018), for every library
number: the lib_numbers.tex macros (stage_h.py), plus the numbers not in macros (unevaluable quantities, strategy
ratios, sampling, LP counts). Writes compare_v018.csv; prints the table. usage: python -B compare_v018.py"""
import csv
import json
import os
import re
from collections import Counter

V = os.path.dirname(os.path.abspath(__file__))
O = os.path.dirname(V)
rows = []


def add(group, name, a, b, src):
    rows.append(dict(group=group, number=name, v36c03686=a, v018dd88f=b, changed='' if str(a) == str(b) else 'CHANGED', source=src))


def macros(d):
    p = os.path.join(d, 'lib_numbers.tex')
    if not os.path.exists(p):
        return {}
    return dict(re.findall(r'\\newcommand\{\\(\w+)\}\{([^}]*)\}', open(p, encoding='utf-8').read()))


ma, mb = macros(O), macros(V)
for k in list(ma) + [k for k in mb if k not in ma]:
    add('lib_numbers.tex', '\\' + k, ma.get(k, '-'), mb.get(k, '-'), 'stage_h.py')


def jl(d, f):
    p = os.path.join(d, f)
    return json.load(open(p, encoding='utf-8')) if os.path.exists(p) else None


qa, qb = jl(O, 'quantities.json'), jl(V, 'quantities.json')
add('Characterize', 'traced quantities', len(qa['quantities']), len(qb['quantities']), 'quantities.json')
add('Characterize', 'nonlinear quantities', sum(not q['linear'] for q in qa['quantities']), sum(not q['linear'] for q in qb['quantities']), 'quantities.json')
add('Characterize', 'unevaluable quantities (resolution problems)', len(qa['problems']), len(qb['problems']), 'quantities.json')


def rd(d, f):
    p = os.path.join(d, f)
    return [r for r in csv.DictReader(l for l in open(p, encoding='utf-8') if not l.startswith('#'))] if os.path.exists(p) else []


for d_, tag in ((O, 'a'), (V, 'b')):
    pass
sa, sb = rd(O, 'selected.csv'), rd(V, 'selected.csv')
add('Selection', 'systems', len(sa), len(sb), 'selected.csv')
add('Selection', 'sources', len(rd(O, 'sources_intervals.csv')), len(rd(V, 'sources_intervals.csv')), 'sources_intervals.csv')
sca, scb = rd(O, 'run_full_score.csv'), rd(V, 'run_full_score.csv')
for st in ('violated', 'at_bound', 'holds'):
    add('Score', 'rules ' + st, sum(r['status'] == st for r in sca), sum(r['status'] == st for r in scb), 'run_full_score.csv')
add('Score', 'rules (total)', len(sca), len(scb), 'run_full_score.csv')
ea, eb = jl(O, 'run_full_E6_summary.json') or {}, jl(V, 'run_full_E6_summary.json') or {}
for k in ea:
    for f in ('applicable', 'total', 'ratio_to_causa', 'more_than_causa', 'max_ratio', 'failing'):
        add('Adjust strategies (E6)', '%s %s' % (ea[k].get('name', k), f), ea[k].get(f, '-'), eb.get(k, {}).get(f, '-'), 'run_full_E6_summary.json')
ga, gb = jl(O, 'run_full_groups.json') or [], jl(V, 'run_full_groups.json') or []
for v in ('realizable', 'unrealizable'):
    add('Adjust groups', 'groups ' + v, sum(g['verdict'] == v for g in ga), sum(g['verdict'] == v for g in gb), 'run_full_groups.json')
add('Adjust groups', 'groups (total)', len(ga), len(gb), 'run_full_groups.json')
ba, bb = rd(O, 'run_full_B_audit.csv'), rd(V, 'run_full_B_audit.csv')
for f, vals in (('decision', ('irredundant', 'redundant', 'vacuous', 'undecided')), ('status', ('defined', 'malformed'))):
    for v in vals:
        add('Audit per scoped element', '%s %s' % (f, v), sum(r[f] == v for r in ba), sum(r[f] == v for r in bb), 'run_full_B_audit.csv')
add('Audit per scoped element', 'contradictory groups', sum(r['group_contradiction'] == '1' for r in ba), sum(r['group_contradiction'] == '1' for r in bb), 'run_full_B_audit.csv')


def nlp(rows_):
    g = {}
    for r in rows_:
        g[(r['scenario'], r['group'])] = int(r['n_lp'])
    return sum(g.values())


add('LP counts', 'audit LPs (per scoped element)', nlp(ba), nlp(bb), 'run_full_B_audit.csv (n_lp per group)')
add('LP counts', 'group Eq. 8 LPs (realizable groups)', sum(g['verdict'] == 'realizable' for g in ga), sum(g['verdict'] == 'realizable' for g in gb), 'one exact-checked LP per realizable group')
with open(os.path.join(V, 'compare_v018.csv'), 'w', encoding='utf-8', newline='') as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator='\n'); w.writeheader(); w.writerows(rows)
for r in rows:
    print('%-26s %-52s %-22s %-22s %s' % (r['group'], r['number'][:52], str(r['v36c03686'])[:22], str(r['v018dd88f'])[:22], r['changed']))
