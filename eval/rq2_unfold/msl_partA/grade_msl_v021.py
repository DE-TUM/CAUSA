"""Grade MSL Parts A and B (msl/RULE_PROTOCOL_AMENDMENT2.md with Amendment 2a).

usage: python grade_msl_v021.py MSL_DIR OUT_DIR
Reads OUT_DIR/msl_states.csv (eval_msl_v021.m) and, if present, the revision
program's OUT_DIR/msl_plan.json and msl_runs.jsonl; MSL_DIR/rq3_spec/rq3_soundness.csv
and rules_v021.csv. Writes OUT_DIR/msl_partA.csv, msl_partB.csv, msl_report.md,
each CSV starting with the stamp line of msl_states.csv (same run).
Part A (graded): signed D_e contains [inner_lower, inner_upper]; any failure is a STOP.
Reported: half-widths from the bounds; r_e - outer_hw, r_e/outer_hw; naive; radii.
Part B: verdict r_e <= bound (pass), r_e > bound (violated), undefined (never pass).
"""
import csv, io, json, os, sys

msl, out = sys.argv[1:3]
lines = io.open(os.path.join(out, 'msl_states.csv'), encoding='utf-8').read().splitlines()
stamp = lines[0]
st = {(r['system'], r['symbol']): r for r in csv.DictReader(l for l in lines if not l.startswith('#'))}
f = lambda x: float(x) if x not in ('', 'undefined', 'NaN', 'nan') else None
sound = [r for r in csv.DictReader(io.open(os.path.join(msl, 'rq3_spec', 'rq3_soundness.csv'), encoding='utf-8')) if r['in_strict_set'] == 'True']
rules = list(csv.DictReader(io.open(os.path.join(msl, 'rq3_spec', 'rules_v021.csv'), encoding='utf-8')))

A, stop = [], []
for r in sound:
    s = st[(r['folder'], r['element_id'])]
    lo, hi, re = f(s['D_lo']), f(s['D_hi']), f(s['r_e'])
    il, iu, ol, ou, nl, nu = (float(r[k]) for k in ('inner_lower', 'inner_upper', 'outer_lower', 'outer_upper', 'naive_ia_lower', 'naive_ia_upper'))
    contains = lo is not None and lo <= il and hi >= iu
    if not contains:
        stop.append((r['folder'], r['element_id'], lo, hi, il, iu))
    ihw, ohw, nhw = (iu - il) / 2, (ou - ol) / 2, (nu - nl) / 2
    nom = float(r['nominal_lo']) if r.get('nominal_lo') else None
    A.append(dict(system=r['folder'], element=r['element_id'], D_status=s['D_status'], D_lo=s['D_lo'], D_hi=s['D_hi'], r_e=s['r_e'],
                  a_lambda=s['a_lambda'], contains_inner=int(contains), inner_hw=repr(ihw), outer_hw=repr(ohw), naive_hw=repr(nhw),
                  r_minus_outer=repr(re - ohw) if re is not None else '', r_over_outer=repr(re / ohw) if (re is not None and ohw > 0) else '',
                  r_minus_outer_rel_nominal=repr((re - ohw) / abs(nom)) if (re is not None and nom) else '',
                  r_over_naive=repr(re / nhw) if (re is not None and nhw > 0) else '',
                  first_order_hw=r['first_order_halfwidth'], first_order_below_inner_hw=int(float(r['first_order_halfwidth']) < ihw),
                  inner_radius=r['inner_halfwidth'], outer_radius=r['outer_halfwidth']))

B = []
for r in rules:
    s = st[(r['system'], r['quantity'])]
    re, b, lo, hi, n = f(s['r_e']), float(r['bound']), f(s['D_lo']), f(s['D_hi']), float(r['nominal'])
    verdict = 'undefined' if re is None else ('pass' if re <= b else 'violated')
    B.append(dict(rule_id=r['rule_id'], system=r['system'], quantity=r['quantity'], bound_family=r['bound_family'], bound=r['bound'],
                  r_e=s['r_e'], verdict=verdict, margin=repr(b - re) if re is not None else '',
                  deviation=repr(max(hi - n, n - lo)) if lo is not None else '', a_lambda=s['a_lambda'], sources=s['sources'], a=s['a']))
plan = {}
if os.path.exists(os.path.join(out, 'msl_plan.json')):
    P = json.load(io.open(os.path.join(out, 'msl_plan.json'), encoding='utf-8')); P = P.get('tasks', P)
    plan = {p['id']: p for p in P}
runs = {}
if os.path.exists(os.path.join(out, 'msl_runs.jsonl')):
    for l in io.open(os.path.join(out, 'msl_runs.jsonl'), encoding='utf-8'):
        if l.strip() and not l.startswith('#'):
            j = json.loads(l); runs[j.get('task')] = j
for b in B:
    p, rr = plan.get(b['rule_id'], {}), runs.get(b['rule_id'], {})
    cj, rj = p.get('causa_joint') or {}, rr.get('causa_joint') or {}
    b.update(rev_status=cj.get('status', ''), rev_k=json.dumps(cj.get('k')) if cj.get('k') else '',
             rev_cut=repr(sum(1 - v for v in cj['k'].values())) if cj.get('k') else '',
             rev_value=repr(rj.get('value')) if 'value' in rj else '', rev_readback_equal=rj.get('readback_equal', ''),
             rev_resolved=rj.get('resolved', ''))


def write(name, rows):
    with io.open(os.path.join(out, name), 'w', encoding='utf-8', newline='\n') as fo:
        fo.write(stamp + '\n')
        w = csv.DictWriter(fo, fieldnames=list(rows[0].keys()), lineterminator='\n'); w.writeheader(); w.writerows(rows)


write('msl_partA.csv', A); write('msl_partB.csv', B)
nz = [a for a in A if float(a['outer_hw']) > 0]
z = [a for a in A if float(a['outer_hw']) == 0]
cnt = lambda v: sum(x['verdict'] == v for x in B)
rep = ['# MSL Parts A and B', '', 'Stamp: `%s`' % stamp, '',
       '## Part A (74 strict elements)', '',
       '- **Soundness, D_e contains the inner interval: %d of %d.**%s' % (sum(a['contains_inner'] for a in A), len(A), ' **STOP: %s**' % stop if stop else ''),
       '- Non-zero outer interval: %d elements; r_e / outer_hw from %s to %s.' % (len(nz), min((float(a['r_over_outer']) for a in nz), default='-'), max((float(a['r_over_outer']) for a in nz), default='-')),
       '- Zero outer interval: %d elements; r_e from %s to %s.' % (len(z), min((float(a['r_e']) for a in z if a['r_e'] not in ('', 'undefined')), default='-'), max((float(a['r_e']) for a in z if a['r_e'] not in ('', 'undefined')), default='-')),
       '- First-order half-width below the inner half-width (from the bounds): %d of %d non-zero-width elements.' % (sum(a['first_order_below_inner_hw'] for a in nz), len(nz)),
       '', '## Part B (62 rules)', '',
       '- pass %d, violated %d, undefined %d.' % (cnt('pass'), cnt('violated'), cnt('undefined')), '',
       '| rule | r_e | bound | verdict | revision k | cut | re-propagated | readback |', '|---|---|---|---|---|---|---|---|']
rep += ['| %s | %s | %s | %s | %s | %s | %s | %s |' % (b['rule_id'], b['r_e'], b['bound'], b['verdict'], b['rev_k'], b['rev_cut'], b['rev_value'], b['rev_readback_equal']) for b in B]
io.open(os.path.join(out, 'msl_report.md'), 'w', encoding='utf-8', newline='\n').write('\n'.join(rep) + '\n')
print('\n'.join(rep[:14]))
sys.exit(2 if stop else 0)
