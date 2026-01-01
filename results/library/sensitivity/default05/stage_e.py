"""E: strategies per realizable group of violated rules sharing sources (LibraryCorpus 3e5ed1fa).
  eq8        group Eq. 8 LP (run_full_groups.json)
  greedy     greedy by contribution per rule (linear: exact; nonlinear: ordered revision with renewed propagation, F),
             combined by the minimum k per shared source
  tighten    tighten-all: one common factor kappa per group, k_s = max(kappa, k_min_s), largest kappa meeting all rules
  exhaustive smallest source subset whose removal (k_s = 0) meets all rules of the group
Every revision is re-propagated: linear rules exactly (Proposition 1), nonlinear rules by taylorRemainder (mq_jobs.m).
usage: python -B stage_e.py jobs | report"""
import csv
import itertools
import json
import os
import sys
from fractions import Fraction as Fr

OUT = os.path.dirname(os.path.abspath(__file__))
MODE = sys.argv[1]
Q = json.load(open(os.path.join(OUT, 'quantities.json'), encoding='utf-8'))['quantities']
T = json.load(open(os.path.join(OUT, 'tasks.json'), encoding='utf-8'))
G = [g for g in json.load(open(os.path.join(OUT, 'run_full_groups.json'), encoding='utf-8')) if g['verdict'] == 'realizable']
rd = lambda p: list(csv.DictReader(l for l in open(os.path.join(OUT, p), encoding='utf-8') if not l.startswith('#')))  # noqa: E731
att = {(int(r['id']), r['run']): r for r in rd('mq_attr.csv')}
score = {(r['library'], r['system_key'], r['quantity']): r for r in rd('run_full_score.csv')}
kmin = {(r['library'], r['system_key'], r['source']): Fr(r['k_min_exact']) for r in rd('kmin.csv')}
F = lambda v: Fr(float(v))  # noqa: E731  the exact binary value of the double (2026-10-24; was Fr(repr(.)), the shortest round-trip decimal)
CHORD = [(Fr(i, 20), Fr(i + 1, 20)) for i in range(20)]
byq = {(x['library'], x['system_key'], x['quantity']): (t, x) for t, x in zip(T, Q)}
fjobs = {j['tag']: j for j in json.load(open(os.path.join(OUT, 'jobs.json'), encoding='utf-8'))}
fres = {int(r['job']): r for r in rd('mq_jobs.csv')}


def member(L, key, q):
    t, x = byq[(L, key, q)]
    r = att[(t['id'], 'full')]
    return dict(t=t, x=x, a=[abs(F(v)) for v in r['coef'].split(';')], lam=(F(r['rem_hi']) - F(r['rem_lo'])) / 2,
                eps=F(score[(L, key, q)]['bound']), linear=x['linear'])


def model_r(m, k):
    """predicted r for revision k (dict source -> k): linear exact; nonlinear shrinking-remainder model."""
    ks = [k[s] for s in m['t']['sources']]
    r = sum(a * kv for a, kv in zip(m['a'], ks))
    if not m['linear']:
        u = max(ks)
        r += m['lam'] * max([Fr(0)] + [(a0 + a1) * u - a0 * a1 for a0, a1 in CHORD])
    return r


def box(m, k):
    lo, hi = [], []
    for s, l, h in zip(m['t']['sources'], m['t']['lo'], m['t']['hi']):
        c, w = (l + h) / 2, (h - l) / 2
        lo.append(c - float(k[s]) * w); hi.append(c + float(k[s]) * w)
    return lo, hi


plans = []
for g in G:
    mem = [member(g['L'], g['key'], q) for q in g['quantities']]
    srcs = g['srcs']
    km = {s: kmin[(g['L'], g['key'], s)] for s in srcs}
    eq8 = {s: Fr(v) for s, v in zip(srcs, g['k'])}
    # greedy by contribution, per rule, combined by the minimum k per shared source
    greedy = {s: Fr(1) for s in srcs}
    for m in mem:
        if m['linear']:
            k = {s: Fr(1) for s in m['t']['sources']}
            resid = sum(m['a']) - m['eps']
            for j in sorted(range(len(m['a'])), key=lambda j: -m['a'][j]):
                if resid <= 0:
                    break
                s = m['t']['sources'][j]
                red = m['a'][j] * (1 - km[s])
                if red >= resid:
                    k[s] = 1 - resid / m['a'][j]; resid = Fr(0)
                else:
                    k[s] = km[s]; resid -= red
        else:
            jr = fres[fjobs['F|%d' % m['t']['id']]['job']]
            k = dict(zip(m['t']['sources'], [F(v) for v in jr['k'].split(';')]))
        for s, v in k.items():
            greedy[s] = min(greedy[s], v)
    # tighten-all: largest common kappa (bisection on the exact model, 60 steps)
    def ok(kap):
        k = {s: max(kap, km[s]) for s in srcs}
        return all(model_r(m, k) <= m['eps'] for m in mem)
    lo_k, hi_k = Fr(0), Fr(1)
    if ok(hi_k):
        lo_k = hi_k
    for _ in range(60):
        if hi_k - lo_k <= Fr(1, 10 ** 15):
            break
        mid = (lo_k + hi_k) / 2
        if ok(mid):
            lo_k = mid
        else:
            hi_k = mid
    tight = {s: max(lo_k, km[s]) for s in srcs}
    # exhaustive: subsets by size; removal sets k = 0
    subsets = [set(c) for n in range(0, len(srcs) + 1) for c in itertools.combinations(srcs, n)]
    plans.append(dict(g=g, mem=mem, srcs=srcs, eq8=eq8, greedy=greedy, tight=tight, subsets=subsets))

if MODE == 'jobs':
    jobs = []
    for pi, p in enumerate(plans):
        for strat in ('eq8', 'greedy', 'tight'):
            for mi, m in enumerate(p['mem']):
                if not m['linear']:
                    lo, hi = box(m, p[strat])
                    jobs.append(dict(job=len(jobs), kind='eval', tag='E|%d|%s|%d' % (pi, strat, mi), rhs=m['t']['rhs'], in_safe=m['t']['in_safe'], lo=lo, hi=hi))
        for si, sub in enumerate(p['subsets']):
            k = {s: (Fr(0) if s in sub else Fr(1)) for s in p['srcs']}
            for mi, m in enumerate(p['mem']):
                if not m['linear']:
                    lo, hi = box(m, k)
                    jobs.append(dict(job=len(jobs), kind='eval', tag='E|%d|ex%d|%d' % (pi, si, mi), rhs=m['t']['rhs'], in_safe=m['t']['in_safe'], lo=lo, hi=hi))
    json.dump(jobs, open(os.path.join(OUT, 'jobs_e.json'), 'w', encoding='utf-8'))
    print(len(plans), 'groups;', len(jobs), 'renewed propagations')
    sys.exit(0)

ej = {j['tag']: j for j in json.load(open(os.path.join(OUT, 'jobs_e.json'), encoding='utf-8'))}
er = {int(r['job']): r for r in rd('mq_jobs_e.csv')}


def meets(pi, tagk, p, k):
    """re-propagated check of all rules of the group: linear exact, nonlinear from the renewed propagation."""
    for mi, m in enumerate(p['mem']):
        if m['linear']:
            r = sum(a * k[s] for a, s in zip(m['a'], m['t']['sources']))
        else:
            r = F(er[ej['E|%d|%s|%d' % (pi, tagk, mi)]['job']]['r'])
        if r > m['eps']:
            return False
    return True


rows, tot = [], {s: Fr(0) for s in ('eq8', 'greedy', 'tight', 'exhaustive')}
for pi, p in enumerate(plans):
    res = {}
    for strat in ('eq8', 'greedy', 'tight'):
        k = p[strat]
        res[strat] = (sum(1 - v for v in k.values()), meets(pi, strat, p, k))
    ex = None
    for si, sub in enumerate(p['subsets']):
        k = {s: (Fr(0) if s in sub else Fr(1)) for s in p['srcs']}
        if meets(pi, 'ex%d' % si, p, k):
            ex = (Fr(len(sub)), True); break
    res['exhaustive'] = ex if ex else (Fr(len(p['srcs'])), False)
    for s in tot:
        tot[s] += res[s][0]
    rows.append([p['g']['L'], p['g']['gid'], len(p['mem']), len(p['srcs']), sum(not m['linear'] for m in p['mem'])] +
                [x for s in ('eq8', 'greedy', 'tight', 'exhaustive') for x in (float(res[s][0]), res[s][1])])
with open(os.path.join(OUT, 'run_full_E_strategies.csv'), 'w', encoding='utf-8', newline='') as f:
    f.write('# E per realizable group: total tightening sum(1 - k_s) per strategy and whether the re-propagated revision meets every rule of the group\n')
    w = csv.writer(f)
    w.writerow(['library', 'group', 'rules', 'sources', 'nonlinear_rules'] + [x for s in ('eq8', 'greedy', 'tighten_all', 'exhaustive') for x in (s + '_tightening', s + '_meets_all')])
    w.writerows(rows)
summary = {}
for i, s in enumerate(('eq8', 'greedy', 'tight', 'exhaustive')):
    tt = [r[5 + 2 * i] for r in rows]; okk = [r[6 + 2 * i] for r in rows]; e8 = [r[5] for r in rows]
    more = sum(1 for a, b in zip(tt, e8) if a > b * (1 + 1e-9) + 1e-15)
    ratios = [a / b for a, b in zip(tt, e8) if b > 0]
    summary[s] = dict(total=float(tot[s]), total_over_eq8=float(tot[s] / tot['eq8']), groups_more_than_eq8=more,
                      max_ratio=max(ratios), groups_failing=sum(not o for o in okk), groups=len(rows))
    print('%-10s total %.6g (x%.4f of Eq. 8)  more than Eq. 8 in %d of %d groups, max ratio %.4g, fails in %d' % (
        s, float(tot[s]), float(tot[s] / tot['eq8']), more, len(rows), max(ratios), sum(not o for o in okk)))
json.dump(summary, open(os.path.join(OUT, 'run_full_E_summary.json'), 'w', encoding='utf-8'), indent=1)
