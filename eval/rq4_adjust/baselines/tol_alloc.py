"""Tolerance-allocation baselines (Chase & Parkinson) against CAUSA's revision, on every violated rule or group where
tighten-all runs. Tightening is sum over the sources reaching the element of (1 - k_s).

  proportional   tighten-all: one common k for all sources (k_s = max(k, k_min_s) in the library), the existing
                 tighten-all records (corpus, UncertainTree, CoCoME: p3_batch tighten_all; library: stage_e tight;
                 AADL: analytic for affine sums, as subjects/aadl/gates/G2/tools/paper_numbers.py)
  equal          equal tolerance: the same absolute reduction delta of every source's half-width hw_s, clipped at
                 k_min: k_s = max(1 - delta / hw_s, k_min_s), the smallest delta that meets the bound by renewed
                 propagation. AADL and the affine library groups: exact (affine sums; Proposition 1 holds, the
                 prediction is renewed propagation); library groups with nonlinear rules: the point replay of the
                 library's propagation (lib_replay_check.csv), bisection on delta; corpus, UncertainTree, CoCoME:
                 MATLAB renewed propagation (equal_tol.m), bisection on delta.
Sources with different units in one rule make an equal absolute reduction unit-dependent; they are flagged.

  prepare  python tol_alloc.py prepare <out dir>  -> aadl.csv, library.csv (computed here), matlab_tasks.json
  merge    python tol_alloc.py merge <out dir>    -> all.csv, summary.csv (reads equal_tol_matlab.jsonl)"""
import csv
import glob
import json
import math
import os
import statistics as st
import sys
from fractions import Fraction as Fr

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, '..', '..', '..'))
sys.path.insert(0, os.path.join(ROOT, 'approach', 'replay'))
import replay as RP  # noqa: E402

A5 = os.path.join(ROOT, 'results', 'rq4_adjust', 'data', 'a5')
V = os.path.join(ROOT, 'results', 'library', 'v018')
GA = os.path.join(ROOT, 'subjects', 'aadl')
rd = lambda p: list(csv.DictReader(l for l in open(p, encoding='utf-8') if not l.startswith('#')))  # noqa: E731
L = lambda x: x if isinstance(x, list) else ([] if x in (None, '') else [x])  # noqa: E731


def jl(p):
    return [json.loads(l) for l in open(p, encoding='utf-8') if l.startswith('{')]


def equal_delta_affine(a, hw, km, target):
    """smallest delta >= 0 with sum a_s max(1 - delta/hw_s, km_s) <= target (exact; the left side is piecewise linear,
    non-increasing in delta); None if not even all k = k_min meets it."""
    S = [s for s in a if hw[s] > 0]
    f = lambda d: sum(a[s] * max(1 - d / hw[s], km[s]) for s in a)  # noqa: E731
    if f(Fr(0)) <= target:
        return Fr(0)
    bps = sorted({hw[s] * (1 - km[s]) for s in S})
    if f(bps[-1]) > target:
        return None
    lo = Fr(0)
    for b in bps:                                           # f is linear on [lo, b]
        if f(b) <= target:
            fl, fb = f(lo), f(b)
            return lo + (fl - target) / (fl - fb) * (b - lo)
        lo = b
    return None


def aadl():
    E = rd(os.path.join(GA, 'expected.csv'))
    AINT = {(x['subject'], x['scenario'], x['element'], x['bound']): (x['lo'], x['hi']) for x in E if x['variant'] == 'A'}
    EV = {(x['variant'], x['rule']): x for x in rd(os.path.join(GA, 'expected_valhi.csv'))}
    R, I, P = {}, {}, {}
    for f in glob.glob(os.path.join(GA, 'gates', 'G2', 'records', '*', '*_runs.jsonl')):
        for x in jl(f):
            R[x['task'].split('/', 2)[2]] = x
    for f in glob.glob(os.path.join(GA, 'gates', 'G2', 'records', '*', '*_info.jsonl')):
        for x in jl(f):
            I[x['task'].split('/', 2)[2]] = x
    for f in glob.glob(os.path.join(GA, 'gates', 'G2', 'records', '*', '*_plan.json')):
        d = json.load(open(f, encoding='utf-8'))
        for p in (d['tasks'] if isinstance(d, dict) else d):
            P[p['id'].split('/', 2)[2]] = p
    out = []
    for x in E:
        if x['verdict'] != 'violated' or x['rule'] not in R:
            continue
        r, inf, cj = R[x['rule']], I[x['rule']], R[x['rule']]['causa_joint']
        if not (cj['status'] == 'ok' and cj.get('resolved') and cj.get('readback_equal')):
            continue
        Re = L(P[x['rule']]['R_e'])
        src = {s['name']: s for s in L(inf['sources'])}
        a = {s: Fr(float(src[s]['a'])) if s in src else Fr(0) for s in Re}
        hw = {s: Fr(float(src[s]['hw'])) if s in src else Fr(0) for s in Re}
        km = {s: Fr(0) for s in Re}
        if r['kind'] == 'mag':
            target, fr = Fr(r['bound']), r['bound'] / r['baseline']
        else:
            Cn = float(EV[(x['variant'], x['rule'])]['nominal_C'])
            target, fr = Fr(r['bound']) - Fr(Cn), (r['bound'] - Cn) / (inf['D'][1] - Cn)
        d = equal_delta_affine(a, hw, km, target)
        eq = None if d is None else float(sum(1 - max(1 - d / hw[s], km[s]) for s in Re if hw[s] > 0))
        out.append(dict(subject='AADL ' + x['variant'], rule=x['rule'], kind=r['kind'], n_sources=len(Re),
                        units='ms', mixed_units=False, causa=cj['cut'], causa_from='Eq. 8 (certified)',
                        tighten_all=len(Re) * (1 - fr), equal=eq, equal_meets=d is not None,
                        equal_check='exact (affine sum)', tighten_meets=True,
                        distinct_key='|'.join(map(str, (x['subject'], x['element'], x['kind'], x['bound'], AINT[(x['subject'], x['scenario'][:-2] if x['variant'] == 'B' and x['scenario'].endswith('_b') else x['scenario'], x['element'], x['bound'])])))))
    return out


def library():
    T = json.load(open(os.path.join(V, 'tasks.json'), encoding='utf-8'))
    Q = json.load(open(os.path.join(V, 'quantities.json'), encoding='utf-8'))['quantities']
    G = json.load(open(os.path.join(V, 'run_full_groups.json'), encoding='utf-8'))
    E6 = {r['group']: r for r in rd(os.path.join(V, 'run_full_E_strategies6.csv'))}
    score = {(r['library'], r['system_key'], r['quantity']): float(r['bound']) for r in rd(os.path.join(V, 'run_full_score.csv'))}
    KM = {(r['library'], r['system_key'], r['source']): r for r in rd(os.path.join(V, 'kmin.csv'))}
    att = {int(r['id']): r for r in rd(os.path.join(V, 'mq_attr.csv')) if r['run'] == 'full'}
    out = []
    for g in G:
        if g['verdict'] != 'realizable':
            continue
        mem = [(t, x) for t, x in zip(T, Q) if x['library'] == g['L'] and x['system_key'] == g['key'] and x['quantity'] in g['quantities']]
        S = list(g['srcs'])
        c, hw = {}, {}
        for t, x in mem:
            for s, l, h in zip(t['sources'], t['lo'], t['hi']):
                c[s] = (l + h) / 2; hw[s] = (h - l) / 2
        km = {s: float(KM[(g['L'], g['key'], s)]['k_min']) for s in S}
        units = sorted({KM[(g['L'], g['key'], s)]['unit'] for s in S})
        nl = any(not x['linear'] for t, x in mem)

        def meets(d):
            k = {s: max(1 - d / hw[s], km[s]) for s in S}
            for t, x in mem:
                eps = score[(x['library'], x['system_key'], x['quantity'])]
                if x['linear']:
                    r = sum(abs(float(v)) * k[s] for v, s in zip(att[t['id']]['coef'].split(';'), t['sources']))
                else:
                    H = [[c[s] - k[s] * hw[s], c[s] + k[s] * hw[s]] for s in t['sources']]
                    tm = RP.taylor_remainder(dict(in_safe=t['in_safe'], rhs_safe=t['rhs'], ws={'pi': math.pi}), H, 1e-12)
                    r = sum(abs(v) for v in tm['coef']) + (tm['rem_raw'][1] - tm['rem_raw'][0]) / 2
                if r > eps:
                    return False
            return True
        dmax = max(hw[s] * (1 - km[s]) for s in S)
        if meets(0.0):
            d = 0.0
        elif not meets(dmax):
            d = None
        else:
            lo, hi = 0.0, dmax
            while hi - lo > 1e-12 * dmax:
                m = (lo + hi) / 2
                lo, hi = (lo, m) if meets(m) else (m, hi)
            d = hi
        eq = None if d is None else sum(1 - max(1 - d / hw[s], km[s]) for s in S)
        e6 = E6[g['gid']]
        out.append(dict(subject='libraries', rule=g['gid'], kind='mag', n_sources=len(S), units=';'.join(units),
                        mixed_units=len(units) > 1, causa=float(e6['causa_tightening']), causa_from=e6['causa_from'],
                        tighten_all=float(e6['tight_tightening']), equal=eq, equal_meets=d is not None,
                        equal_check='replay bisection (nonlinear rules)' if nl else 'exact for linear rules (bisection on delta)',
                        tighten_meets=e6['tight_meets_all'] == 'True',
                        distinct_key=g['gid']))
    return out


def matlab_tasks():
    """corpus multi-source pairs, UncertainTree, CoCoME: task, sources, hw, CAUSA and tighten-all from the records"""
    tasks = {}
    for f in glob.glob(os.path.join(ROOT, 'eval', 'common', 'harness', 'tasks_original', '*.json')):
        for t in L(json.load(open(f, encoding='utf-8'))):
            tasks[t['id']] = t
    arm1 = sum((rd(os.path.join(A5, s, 'rq3_arm1.csv')) for s in ('subjects', 'v21', 'ut')), [])
    ids = sorted({r['task'] for r in arm1 if (r['task'].startswith(('v2/', 'v21/')) and r['n_R_e'] != '1')
                  or r['task'].startswith('utree/')}) + ['cocome/RT', 'cocome/RT-arr174']
    recs = {}
    for f in glob.glob(os.path.join(A5, '*', '*_info.jsonl')) + [os.path.join(ROOT, 'results', 'rq3_score', 'data', 'cocome_arr174', 'cocome_RT_arr174_info.jsonl')]:
        for x in jl(f):
            recs.setdefault(x['task'], {})['info'] = x
    for f in glob.glob(os.path.join(A5, '*', '*_runs.jsonl')) + [os.path.join(ROOT, 'results', 'rq3_score', 'data', 'cocome_arr174', 'cocome_RT_arr174_runs.jsonl')]:
        for x in jl(f):
            recs.setdefault(x['task'], {})['runs'] = x
    out = []
    for i in ids:
        t, inf, run = tasks[i], recs[i]['info'], recs[i]['runs']
        Re = L(inf['R_e'])
        src = {s['name']: s for s in L(inf['sources'])}
        cj, gc, ta = run['causa_joint'], run['greedy_contrib'], run['tighten_all']
        if cj.get('status') == 'ok':
            causa, cfrom = float(cj['cut']), 'Eq. 8 (certified)'
        else:
            causa, cfrom = float(gc['cut']), 'ordered revision (confirmed)'
        units = units_of(t, Re)
        out.append(dict(id=i, file=t['file'], sid=t['sid'], element=t['element'], kind=t['kind'],
                        bound=float(t['eps'] if t['kind'] == 'mag' else t['limit']), names=Re,
                        hw=[float(src[s]['hw']) for s in Re], causa=causa, causa_from=cfrom,
                        tighten_all=len(Re) * (1 - float(ta['f_lo'])) if ta.get('status') == 'ok' else None,
                        tighten_meets=ta.get('status') == 'ok' and float(ta['value_at_lo']) <= float(t['eps'] if t['kind'] == 'mag' else t['limit']),
                        units=';'.join(sorted(set(units))), mixed_units=len(set(units)) > 1))
    return out


def units_of(t, names):
    p = t['file'].replace('data/CoCoME-data/', 'subjects/cocome/').replace('data/external/uncertaintree/', 'subjects/uncertaintree/')
    p = p.replace('data/CPS-MMS-dataset/', 'subjects/corpus/data/CPS-MMS-dataset/').replace('data/DeltaIOT-data/', 'subjects/corpus/data/DeltaIOT-data/')
    d = json.load(open(os.path.join(ROOT, p), encoding='utf-8'))
    for sc in L(d):
        if sc.get('scenario_id') == t['sid']:
            u = {e.get('symbol'): e.get('unit', '') for m in sc['models'] for e in m['elements']}
            return [u.get(s, '?') for s in names]
    return ['?'] * len(names)


def merge(out):
    rows = list(csv.DictReader(open(os.path.join(out, 'aadl.csv'), encoding='utf-8'))) + \
        list(csv.DictReader(open(os.path.join(out, 'library.csv'), encoding='utf-8')))
    MT = {t['id']: t for t in json.load(open(os.path.join(out, 'matlab_tasks.json'), encoding='utf-8'))}
    for x in jl(os.path.join(out, 'equal_tol_matlab.jsonl')):
        t = MT[x['id']]
        subj = 'CoCoME' if x['id'].startswith('cocome') else ('UncertainTree' if x['id'].startswith('utree') else 'corpus')
        rows.append(dict(subject=subj, rule=x['id'], kind=t['kind'], n_sources=len(t['names']), units=t['units'],
                         mixed_units=t['mixed_units'], causa=t['causa'], causa_from=t['causa_from'],
                         tighten_all=t['tighten_all'], tighten_meets=t['tighten_meets'], equal=x.get('tightening'), equal_meets=bool(x.get('meets')),
                         equal_check='MATLAB renewed propagation, bisection on delta (%d propagations, monotone on grid %s)'
                         % (x.get('propagations', 0), x.get('monotone')), distinct_key=x['id']))
    keys = ['subject', 'rule', 'kind', 'n_sources', 'units', 'mixed_units', 'causa', 'causa_from', 'tighten_all', 'tighten_meets', 'equal',
            'equal_meets', 'equal_check', 'distinct_key']
    for r in rows:
        for k in ('causa', 'tighten_all', 'equal'):
            r[k] = float(r[k]) if r[k] not in (None, '', 'None') else None
        r['tighten_ratio'] = r['tighten_all'] / r['causa'] if r['tighten_all'] is not None and r['causa'] else None
        r['equal_ratio'] = r['equal'] / r['causa'] if r['equal'] is not None and r['causa'] else None
    with open(os.path.join(out, 'all.csv'), 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, keys + ['tighten_ratio', 'equal_ratio'], lineterminator='\n'); w.writeheader(); w.writerows(rows)
    summ = []
    for subj in ('corpus', 'UncertainTree', 'CoCoME', 'AADL A', 'AADL B', 'libraries'):
        R = [r for r in rows if r['subject'] == subj]
        if subj.startswith('AADL'):                         # one value per distinct rule (first row), as paper_numbers.py
            seen, D = set(), []
            for r in sorted(R, key=lambda r: r['rule']):
                if r['distinct_key'] not in seen:
                    seen.add(r['distinct_key']); D.append(r)
            R = D
        for name in ('tighten_ratio', 'equal_ratio'):
            v = [r[name] for r in R if r[name] is not None]
            summ.append(dict(subject=subj, measure=name, n=len(v), median=st.median(v) if v else None,
                             max=max(v) if v else None, min=min(v) if v else None,
                             meets='%d of %d' % (sum(str(r['equal_meets' if name == 'equal_ratio' else 'tighten_meets']) == 'True' for r in R), len(R)),
                             mixed_unit_rules=sum(str(r['mixed_units']) == 'True' for r in R)))
    with open(os.path.join(out, 'summary.csv'), 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, list(summ[0]), lineterminator='\n'); w.writeheader(); w.writerows(summ)
    for s in summ:
        print(s)


if __name__ == '__main__':
    mode, out = sys.argv[1], sys.argv[2]
    os.makedirs(out, exist_ok=True)
    if mode == 'prepare':
        for name, rows in (('aadl', aadl()), ('library', library())):
            with open(os.path.join(out, name + '.csv'), 'w', newline='', encoding='utf-8') as f:
                w = csv.DictWriter(f, list(rows[0]), lineterminator='\n'); w.writeheader(); w.writerows(rows)
            print(name, len(rows), 'rows; equal meets', sum(r['equal_meets'] for r in rows))
        mt = matlab_tasks()
        json.dump(mt, open(os.path.join(out, 'matlab_tasks.json'), 'w', encoding='utf-8'), indent=1)
        print('matlab tasks', len(mt), [t['id'] for t in mt])
    else:
        merge(out)
