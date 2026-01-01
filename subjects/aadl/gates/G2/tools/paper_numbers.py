"""AADL number map for the paper, variants A and B (B primary), per RQ, from the committed gate records
(subjects/aadl/gates/, expected*.csv, the G2 run records). Read only.

Every rule count is given twice: per scenario row (a requirement checked once per root) and per DISTINCT rule
(subject, element, kind, bound, variant-A interval; a B row maps to its A row through the scenario id without '_b'),
consistent with Table II. A distinct rule's result is taken from its rows; a rule whose rows disagree (verdict,
revision status, number of sources, cross-view, largest-is-best, excess share, tighten-all ratio, ...) is listed in
<out>_root_differences.csv and counted from its first row in sorted order.
Writes <out>.csv (rq, quantity, A_rows, B_rows, A_distinct, B_distinct, note).
usage: python -I paper_numbers.py <CAUSA root> <out.csv>"""
import csv
import glob
import json
import os
import statistics as st
import sys
from collections import defaultdict

C, OUT = sys.argv[1], sys.argv[2]
A = os.path.join(C, 'subjects', 'aadl')
G = os.path.join(A, 'gates')
rd = lambda p: list(csv.DictReader(l for l in open(p, encoding='utf-8') if not l.startswith('#')))  # noqa: E731
lst = lambda x: x if isinstance(x, list) else ([x] if x else [])  # noqa: E731
E = rd(os.path.join(A, 'expected.csv'))
AINT = {(x['subject'], x['scenario'], x['element'], x['bound']): (x['lo'], x['hi']) for x in E if x['variant'] == 'A'}


def dkey(x):
    """distinct rule of an expected.csv row"""
    sc = x['scenario'][:-2] if x['variant'] == 'B' and x['scenario'].endswith('_b') else x['scenario']
    return (x['subject'], x['element'], x['kind'], x['bound'], AINT[(x['subject'], sc, x['element'], x['bound'])])


rows, diffs = [], []


def add(rq, q, ar, br, ad, bd, note=''):
    rows.append([rq, q, ar, br, ad, bd, note])


def count(v, rowset, pred, label):
    """rows and distinct rules satisfying pred; a distinct rule whose rows disagree is listed"""
    nr, per = 0, defaultdict(list)
    for x in rowset:
        if x['variant'] != v:
            continue
        ok = bool(pred(x))
        nr += int(ok)
        per[dkey(x)].append((x['rule'], ok))
    nd = 0
    for k, vals in sorted(per.items()):
        if len({o for _, o in vals}) > 1:
            diffs.append([v, label, '|'.join(map(str, k)), ';'.join('%s=%s' % (r, o) for r, o in vals)])
        nd += int(sorted(vals)[0][1])
    return nr, nd


# ---------------- G2 records
R, I, P = {}, {}, {}
for f in glob.glob(os.path.join(G, 'G2', 'records', '*', '*_runs.jsonl')):
    for l in open(f, encoding='utf-8'):
        if l.strip() and not l.startswith('#'):
            x = json.loads(l); R[x['task'].split('/', 2)[2]] = x
for f in glob.glob(os.path.join(G, 'G2', 'records', '*', '*_info.jsonl')):
    for l in open(f, encoding='utf-8'):
        if l.strip() and not l.startswith('#'):
            x = json.loads(l); I[x['task'].split('/', 2)[2]] = x
for f in glob.glob(os.path.join(G, 'G2', 'records', '*', '*_plan.json')):
    d = json.load(open(f, encoding='utf-8'))
    for p in (d['tasks'] if isinstance(d, dict) else d):
        P[p['id'].split('/', 2)[2]] = p
EV = {(x['variant'], x['rule']): x for x in rd(os.path.join(A, 'expected_valhi.csv'))}


def facts(x):
    """facts of a violated rule row from the run records"""
    r = R[x['rule']]
    inf, cj = I.get(x['rule'], {}), r['causa_joint']
    srcs = [s for s in lst(inf.get('sources')) if s.get('a', 0) > 0]
    f = dict(status=cj['status'], certified=bool(cj['status'] == 'ok' and cj.get('resolved') and cj.get('readback_equal')),
             multi=len(srcs) > 1, cross=x['cross_view'] == 'yes',
             zero_source=bool(P[x['rule']]['causa_joint'].get('zero_source_certificate')))
    if f['multi'] and r['kind'] == 'mag':
        rm = {q['source']: q['value'] for q in lst(r['removal'])}
        top = max(srcs, key=lambda s: s['a'])['name']
        f['largest_is_best'] = rm[top] <= min(rm.values()) + 1e-12 * max(1, abs(min(rm.values())))
        f['excess'] = min(1.0, (r['baseline'] - rm[top]) / (r['baseline'] - r['bound']))
    if f['certified']:
        gc = r.get('greedy_contrib', {})
        f['joint_equal_greedy'] = gc.get('status') == 'ok' and abs(gc['cut'] - cj['cut']) <= 1e-9 * max(1, gc['cut'])
        n = len(lst(P[x['rule']]['R_e']))
        if r['kind'] == 'mag':
            fr = r['bound'] / r['baseline']
        else:
            Cn = float(EV[(x['variant'], x['rule'])]['nominal_C'])
            fr = (r['bound'] - Cn) / (inf['D'][1] - Cn)
        f['tighten_ratio'] = n * (1 - fr) / cj['cut']
    return f


F = {x['rule']: facts(x) for x in E if x['verdict'] == 'violated'}
mag = [x for x in E if x['kind'] == 'mag_arr']
vh = [x for x in E if x['kind'] == 'valhi']
vmag = [x for x in mag if x['verdict'] == 'violated']
vvh = [x for x in vh if x['verdict'] == 'violated']


def g(key):
    return lambda x: (F.get(x['rule']) or {}).get(key)


def both(rq, q, rowset, pred, note=''):
    ar, ad = count('A', rowset, pred, q)
    br, bd = count('B', rowset, pred, q)
    add(rq, q, ar, br, ad, bd, note)


# ---------------- RQ1
sc3 = rd(os.path.join(G, 'G3', 'score.csv'))
eqm = {r['file'] for r in rd(os.path.join(G, 'G3', 'classification.csv')) if r['class'] == 'equivalent mutant'}
pv = {v: [r for r in sc3 if r['variant'] == v] for v in 'AB'}
na = 'per audit input (mutants are generated per scenario input; no distinct-rule analogue)'
add('RQ1', 'mutants', len(pv['A']), len(pv['B']), '', '', na)
add('RQ1', 'equivalent mutants', sum(r['file'] in eqm for r in pv['A']), sum(r['file'] in eqm for r in pv['B']), '', '', na)
add('RQ1', 'defects detected / defects', '%d / %d' % (sum(r['detected'] == '1' for r in pv['A']), sum(r['file'] not in eqm for r in pv['A'])),
    '%d / %d' % (sum(r['detected'] == '1' for r in pv['B']), sum(r['file'] not in eqm for r in pv['B'])), '', '', na)
add('RQ1', 'false reports', sum(r['false_report'] == '1' for r in pv['A']), sum(r['false_report'] == '1' for r in pv['B']), '', '', na)
base = {}
for r in rd(os.path.join(G, 'G3', 'base.csv')):
    rid = r['rule_id'][:-2] if r['rule_id'].endswith('_b') else r['rule_id']
    base[rid] = r['decision']
both('RQ1', 'magnitude rules audited (clean inputs, controls)', mag, lambda x: x['rule'] in base)
both('RQ1', 'clean-input contradictions', mag, lambda x: base.get(x['rule']) == 'contradiction')
both('RQ1', 'vacuous authored jitter rules', mag, lambda x: base.get(x['rule']) == 'vacuous',
     'every contributor semantics-derived (sampling [0, Period], Period as default Deadline), fixed in B: D_e a point, r_e = 0')
both('RQ1', 'value bounds excluded from the audit', vh, lambda x: True, 'outside the audit semantics (Definition 2)')
# ---------------- RQ2
g1 = {(r['variant'], r['rule']): float(r['max_rel_diff']) for r in rd(os.path.join(G, 'G1.csv'))}
both('RQ2', 'rules', E, lambda x: True, 'mag_arr + valhi')
both('RQ2', 'rules whose D_e agrees with the oracle (rel. diff <= 1e-9)', E, lambda x: g1[(x['variant'], x['rule'])] <= 1e-9)
# ---------------- RQ3
both('RQ3', 'violated magnitude rules', mag, lambda x: x['verdict'] == 'violated')
both('RQ3', '... with several sources', vmag, g('multi'), 'CAUSA attribution, a_e(s) > 0')
both('RQ3', '... with a source in another view than the rule element', vmag, g('cross'))
both('RQ3', '... largest contribution is the best single removal (re-propagated)', vmag, g('largest_is_best'), 'of the multi-source ones')
# ---------------- RQ4
both('RQ4', 'magnitude revisions certified and confirmed', vmag, g('certified'))
both('RQ4', 'magnitude rules certified unrealizable', vmag, lambda x: g('status')(x) == 'unrealizable')
both('RQ4', 'violated value bounds', vh, lambda x: x['verdict'] == 'violated')
both('RQ4', 'value-bound revisions certified and confirmed', vvh, g('certified'))
both('RQ4', 'value bounds certified unrealizable (nominal value exceeds the bound)', vvh,
     lambda x: g('status')(x) == 'unrealizable' and EV[(x['variant'], x['rule'])]['realizable'] == 'no')
both('RQ4', '... of which zero-source (no source reaches the element)', vvh, g('zero_source'))
both('RQ4', 'certified revisions where joint equals greedy by contribution', vmag + vvh, g('joint_equal_greedy'),
     'never cheaper: separable affine sums (fractional knapsack)')


def distinct_vals(v, rowset, key):
    per = defaultdict(list)
    for x in rowset:
        if x['variant'] == v and g(key)(x) is not None:
            per[dkey(x)].append((x['rule'], g(key)(x)))
    for k, vals in per.items():
        vs = [q for _, q in vals]
        if max(vs) - min(vs) > 1e-9:
            diffs.append([v, key, '|'.join(map(str, k)), ';'.join('%s=%.6g' % (r, q) for r, q in vals)])
    return [sorted(vals)[0][1] for vals in per.values()], [q for vals in per.values() for _, q in vals]


def mr(xs):
    return '%.2f (%.2f-%.2f)' % (st.median(xs), min(xs), max(xs)) if xs else ''


exA_d, exA_r = distinct_vals('A', vmag, 'excess')
exB_d, exB_r = distinct_vals('B', vmag, 'excess')
add('RQ3', 'median share of the excess removed by the largest (range)', mr(exA_r), mr(exB_r), mr(exA_d), mr(exB_d),
    'multi-source violated; capped at 1')
tA_d, tA_r = distinct_vals('A', vmag + vvh, 'tighten_ratio')
tB_d, tB_r = distinct_vals('B', vmag + vvh, 'tighten_ratio')
add('RQ4', 'tighten-all cut / joint cut, median (range)', mr(tA_r), mr(tB_r), mr(tA_d), mr(tB_d), 'uniform k, analytic for affine sums')
with open(OUT, 'w', encoding='utf-8', newline='') as f:
    w = csv.writer(f, lineterminator='\n')
    w.writerow(['rq', 'quantity', 'A_rows', 'B_rows', 'A_distinct', 'B_distinct', 'note'])
    w.writerows(rows)
with open(OUT.replace('.csv', '_root_differences.csv'), 'w', encoding='utf-8', newline='') as f:
    w = csv.writer(f, lineterminator='\n')
    w.writerow(['variant', 'quantity', 'distinct_rule', 'rows'])
    w.writerows(diffs)
for r in rows:
    print('%-4s %-70s rows A %-14s B %-14s | distinct A %-18s B %-18s' % (r[0], r[1][:70], r[2], r[3], r[4], r[5]))
print('rules whose result differs across roots:', len(diffs))
for d in diffs:
    print('  ', d)
