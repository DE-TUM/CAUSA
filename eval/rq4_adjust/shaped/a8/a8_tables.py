"""Amendment A8, steps 5-8 tables (docs/amendments/A8.md). Reads only; every row carries the stamp of
its records (analysis commit, pin_ok), this planner's code commit and the remainder mode.

usage: python a8_tables.py <tag A5 dir> <a8 results dir> <A6 step-6 dir> <previous MSL dir> <MSL rules csv>

step 5  results/a8/step5/a8_lemma_summary.csv, stamped per row; STOP if any ratio > 1.
step 6  every Eq. (8) program of the tag's A5 records rebuilt in shaped mode (no propagation);
        programs with a_e(lambda) = 0 must equal the tag's plan (STOP). Run time reported.
step 7  scaled and fixed plans of the step-7 export must equal A6's step-6 plans (STOP); shaped
        results for R-WIND-1, CoCoME RT and the 62 MSL rules with tighten-all, greedy by
        contribution, greedy largest band and exhaustive from the committed records (tag A5 for
        the two subjects, 4dfceb1 for MSL), ratios to both greedies and to the step-8 optimum.
step 8  results/a8/step8/bnb.csv, stamped per row.
Exit 2 on a STOP.
"""
import csv
import glob
import json
import os
import re
import subprocess
import sys
import time
from fractions import Fraction as Fr

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'phase3_build'))
import p3_plan  # noqa: E402

TAG_A5 = 'tag icsa2027-eval A5 records (also in 20d9292)'
PREV_MSL = 'MSL run 4dfceb1'
STEP7 = 'A8 step-7 session'


def L(x):
    return x if isinstance(x, list) else ([] if x is None else [x])


def stamp_of(line):
    m = re.search(r'analysis=(\S+)( \(DIRTY WORKING TREE\))?.*?pin_ok=([01])', line or '')
    return (m.group(1) + (' DIRTY' if m.group(2) else ''), m.group(3)) if m else ('?', '?')


def jl(f):
    lines = open(f, encoding='utf-8').read().splitlines()
    st = stamp_of(lines[0]) if lines and lines[0].startswith('#') else ('?', '?')
    return {j['task']: j for j in (json.loads(x) for x in lines if x.startswith('{'))}, st


def plan(f):
    P = json.load(open(f, encoding='utf-8'))
    return {t['id']: t for t in L(P['tasks'] if isinstance(P, dict) else P)}, P.get('remainder_mode', 'fixed')


def diff(a, b, p=''):
    if type(a) is not type(b):
        return [p]
    if isinstance(a, dict):
        return [q for k in sorted(set(a) | set(b)) for q in diff(a.get(k, '<missing>'), b.get(k, '<missing>'), p + '/' + k)]
    if isinstance(a, list):
        return [p + '[len]'] if len(a) != len(b) else [q for i, (x, y) in enumerate(zip(a, b)) for q in diff(x, y, '%s[%d]' % (p, i))]
    return [] if a == b else [p]


def write(path, rows, head=None):
    keys = []
    for r in rows:
        keys += [k for k in r if k not in keys]
    with open(path, 'w', newline='', encoding='utf-8') as f:
        if head:
            f.write(head + '\n')
        w = csv.DictWriter(f, keys, lineterminator='\n'); w.writeheader(); w.writerows(rows)


def tasks_all(root):
    T = {}
    for f in glob.glob(os.path.join(root, 'eval_fix', '**', '*.json'), recursive=True):
        try:
            for t in L(json.load(open(f, encoding='utf-8'))):
                if isinstance(t, dict) and 'id' in t and 'kind' in t:
                    T.setdefault(t['id'], t)
        except Exception:
            pass
    return T


def csv_stamped(f):
    lines = open(f, encoding='utf-8').read().splitlines()
    st = stamp_of(lines[0])
    return [dict(r, analysis=st[0], pin_ok=st[1]) for r in csv.DictReader(l for l in lines if not l.startswith('#'))]


def strategies(r, R_e):
    """total tightening and r' of the four re-propagated strategies in one runs record."""
    out = {}
    ta = r.get('tighten_all') or {}
    out['tighten_all'] = (len(R_e) * (1 - ta['f_lo']), ta['value_at_lo']) if 'f_lo' in ta else (None, None)
    for nm in ('greedy_contrib', 'greedy'):
        g = r.get(nm) or {}
        out[nm] = (g['cut'], g['value']) if 'cut' in g else (None, None)
    ex = r.get('exhaustive') or {}
    out['exhaustive'] = (ex.get('size'), None) if ex.get('status') == 'ok' else (None, None)
    return out


def main(tag, a8, a6s6, msl_old, rules_csv):
    root = os.path.normpath(os.path.join(HERE, '..', '..'))
    code = subprocess.run(['git', '-C', root, 'rev-parse', '--short=12', 'HEAD'], capture_output=True, text=True).stdout.strip() or 'no-git'
    if subprocess.run(['git', '-C', root, 'status', '--porcelain'], capture_output=True, text=True).stdout.strip():
        code += ' DIRTY'
    T = tasks_all(root)
    stop = []
    # ------------------------------------------------------------------ step 5
    s5 = csv_stamped(os.path.join(a8, 'step5', 'a8_lemma_summary.csv'))
    for r in s5:
        r['mode'] = 'n/a (lemma check: renewed propagation)'
        if r.get('stop') == '1':
            stop.append('step 5: %s' % r['task'])
    write(os.path.join(a8, 'step5_summary.csv'), s5)
    # ------------------------------------------------------------------ step 6
    t0 = time.perf_counter(); s6 = []
    for planf in sorted(glob.glob(os.path.join(tag, '*', '*_plan.json'))):
        if os.sep + 'fixtures_rerun' + os.sep in planf:
            continue
        old, _ = plan(planf)
        info, st = jl(planf.replace('_plan.json', '_info.jsonl'))
        for tid, rec in info.items():
            p3_plan.MODE = 'shaped'
            new = json.loads(json.dumps(p3_plan.plan_task(rec, T[tid])))
            lam = bool(rec.get('a_lambda'))
            d = diff(old[tid], new)
            row = dict(set=os.path.relpath(planf, tag).replace('\\', '/').replace('_plan.json', ''), task=tid,
                       a_lambda_zero=int(not lam), decision_tag=old[tid]['causa_joint'].get('status'),
                       decision_shaped=new['causa_joint'].get('status'), plan_record_diffs=len(d), fields=' '.join(d[:6]),
                       records_analysis=st[0], pin_ok=st[1], plan_code=code, mode='shaped')
            if not lam:
                row['verdict'] = 'identical' if not d else 'STOP: differs'
                if d:
                    stop.append('step 6: %s' % tid)
            else:
                row['verdict'] = 'remainder: no A8 export in the tag records, fixed_fallback' if all(
                    x.startswith(('/causa_joint/a8_reason', '/causa_joint/remainder_mode', '/causa_joint/relations')) for x in d) else 'remainder: OTHER DIFFERENCE'
            s6.append(row)
    dt = time.perf_counter() - t0
    write(os.path.join(a8, 'step6_replan.csv'), s6, '# step 6 run time %.2f s for %d programs (Python only, no propagation)' % (dt, len(s6)))
    # ------------------------------------------------------------------ step 7: identity with A6
    s7d = os.path.join(a8, 'step7')
    info7, st7 = jl(os.path.join(s7d, 'step7_info.jsonl'))
    stamp7 = dict(analysis=st7[0], pin_ok=st7[1], plan_code=code)
    idt = []
    for mode in ('scaled', 'fixed'):
        p7, _ = plan(os.path.join(s7d, 'step7_plan_%s.json' % mode)); p6, _ = plan(os.path.join(a6s6, 'step6_plan_%s.json' % mode))
        for tid in p7:
            d = diff(p6.get(tid), p7[tid])
            if d:
                stop.append('step 7 %s identity: %s' % (mode, tid))
            idt.append(dict(task=tid, mode=mode, plan_diffs_vs_A6=len(d), fields=' '.join(d[:6]), verdict='identical' if not d else 'STOP: differs', **stamp7))
    write(os.path.join(a8, 'step7_identity_A6.csv'), idt)
    # ------------------------------------------------------------------ step 7 and 8 tables
    ps, _ = plan(os.path.join(s7d, 'step7_plan_shaped.json'))
    rp, _ = jl(os.path.join(s7d, 'step7_rprime.jsonl'))
    opt = {}
    bf = os.path.join(a8, 'step8', 'bnb.csv')
    if os.path.exists(bf):
        b8 = csv_stamped(bf)
        write(os.path.join(a8, 'step8_bnb.csv'), [dict(r, mode='evaluation only') for r in b8])
        opt = {r['task']: float(r['optimum_total_tightening']) for r in b8}
    tagr = {}
    for f in glob.glob(os.path.join(tag, '*', '*_runs.jsonl')):
        if os.sep + 'fixtures_rerun' + os.sep not in f:
            tagr.update(jl(f)[0])
    prev, pst = jl(os.path.join(msl_old, 'msl_runs.jsonl'))
    rules = [r['rule_id'] for r in csv.DictReader(open(rules_csv, encoding='utf-8'))]
    rows = []
    for tid in ['v21/wind_turbine/R-WIND-1', 'cocome/RT'] + rules:
        p, rec = ps[tid], info7[tid]
        runs = tagr[tid] if tid in tagr else prev[tid]
        src = TAG_A5 if tid in tagr else PREV_MSL + ' (analysis %s)' % pst[0]
        cj = p['causa_joint']; R_e = L(p['R_e']); eps = runs['bound']
        row = dict(task=tid, eps=eps, r_e=rec['r_e'], decision=cj['status'])
        tt = None
        if cj['status'] == 'ok':
            tt = float(sum(1 - Fr(v) for v in cj['k'].values())); q = rp.get(tid, {})
            reg = '; '.join('%s: %s%s' % (x['relation'], x['regime'], (' d=%.3g' % x['d']) if x.get('d') is not None else '')
                            for x in L(cj.get('relations')))
            row.update(k=json.dumps(cj['k'], sort_keys=True), u_r=json.dumps(cj.get('u'), sort_keys=True), t_r=json.dumps(cj.get('t'), sort_keys=True),
                       regime=reg, total_tightening=tt, r_prime=q.get('r_prime'), r_prime_over_eps=(q.get('r_prime') / eps) if q.get('r_prime') is not None else None,
                       meets_bound='yes' if q.get('meets') else 'no',
                       certificate='exact r_hat %.12g <= eps; candidate %s; dual bound on sum k %.12g' % (cj['rhat_cert'], cj['candidate'], cj['sum_k_upper_bound']),
                       gamma=cj['gap'], gamma_nonneg=cj['gap_nonneg'], prop1_rows=cj.get('prop1_ii'))
        row.update(source_shaped=STEP7, mode='shaped', **stamp7)
        sg = strategies(runs, R_e)
        row.update(tighten_all_tightening=sg['tighten_all'][0], greedy_contrib_tightening=sg['greedy_contrib'][0],
                   greedy_largest_band_tightening=sg['greedy'][0], exhaustive_min_size=sg['exhaustive'][0], source_strategies=src)
        if tt is not None:
            row['ratio_to_greedy_largest_band'] = tt / sg['greedy'][0] if sg['greedy'][0] else None
            row['ratio_to_greedy_by_contribution'] = tt / sg['greedy_contrib'][0] if sg['greedy_contrib'][0] else None
            row['ratio_to_tighten_all'] = tt / sg['tighten_all'][0] if sg['tighten_all'][0] else None
            if tid in opt:
                row['optimum_step8'] = opt[tid]
                row['ratio_to_optimum'] = tt / opt[tid] if opt[tid] else None
        rows.append(row)
    write(os.path.join(a8, 'step7_results.csv'), rows)
    # ------------------------------------------------------------------ fixtures L03, L04
    fx = []
    for m in ('shaped', 'scaled', 'fixed'):
        d = os.path.join(a8, 'fixtures_' + m)
        if not os.path.exists(os.path.join(d, 'fx_plan.json')):
            continue
        pp, pm = plan(os.path.join(d, 'fx_plan.json')); rr, rst = jl(os.path.join(d, 'fx_runs.jsonl'))
        for tid, p in pp.items():
            cj, r = p['causa_joint'], rr[tid]
            fx.append(dict(task=tid, mode=pm, decision=cj['status'], remainder_mode=cj.get('remainder_mode', ''),
                           k=json.dumps(cj.get('k')) if cj.get('k') else '', u_r=json.dumps(cj.get('u')) if cj.get('u') else '',
                           t_r=json.dumps(cj.get('t')) if cj.get('t') else '', candidate=cj.get('candidate'), gamma=cj.get('gap'),
                           regimes='; '.join('%s: %s' % (x['relation'], x['regime']) for x in L(cj.get('relations'))),
                           r_prime=(r.get('causa_joint') or {}).get('value'), meets_bound=(r.get('causa_joint') or {}).get('resolved'),
                           repropagation_optimum_k=(r.get('tighten_all') or {}).get('f_lo'), bound=r['bound'],
                           analysis=rst[0], pin_ok=rst[1], plan_code=code))
    write(os.path.join(a8, 'fixtures_L03_L04.csv'), fx)
    dec = [r for r in rows if r['decision'] == 'ok']
    md = ['# A8 tables', '',
          'step 5: %d subjects; STOP %d' % (len(s5), sum(r.get('stop') == '1' for r in s5)),
          'step 6: %d programs rebuilt in %.2f s; without remainder %d, identical %d' % (
              len(s6), dt, sum(r['a_lambda_zero'] for r in s6), sum(r['verdict'] == 'identical' for r in s6)),
          'step 7: scaled/fixed identical to A6: %d of %d plans' % (sum(r['verdict'] == 'identical' for r in idt), len(idt)),
          'step 7: decided %d of %d; r\' meets eps %d of %d decided' % (len(dec), len(rows), sum(r.get('meets_bound') == 'yes' for r in dec), len(dec)),
          'STOPs: ' + ('; '.join(stop) if stop else 'none')]
    open(os.path.join(a8, 'A8_tables.md'), 'w', encoding='utf-8', newline='\n').write('\n'.join(md) + '\n')
    print('\n'.join(md))
    sys.exit(2 if stop else 0)


if __name__ == '__main__':
    main(*sys.argv[1:6])
