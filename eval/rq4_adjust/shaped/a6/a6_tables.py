"""Amendment A6, steps 5 and 6 (docs/amendments/A6.md; trimmed by the user 2026-10-08). Reads
only; every row carries its stamp: the analysis commit and pin_ok of the records it reads, the
code commit of this planner, and the remainder mode.

usage: python a6_tables.py <tag A5 dir> <step-6 dir> <previous MSL dir> <MSL rules csv> <out dir>

step 5  Every Eq. (8) program of the tag's A5 records (results_v21/a5/*/*_info.jsonl, exported at
        the tag) is rebuilt with this p3_plan.py in scaled mode, no propagation, and its LP
        results (decision, k, objective sum k, gamma; and the whole plan record) are diffed
        against the tag's plan. Programs with a_e(lambda) = 0 must be identical (STOP). Programs
        with a remainder carry no A6 split in the tag's records (fixed_fallback); their scaled
        programs are in step 6. Run time reported.
step 6  R-WIND-1 and CoCoME RT: fixed mode on the step-6 export must equal the tag's A5 records
        (info apart from lambda_split, and plan) before the scaled results are reported (STOP
        otherwise). Then the scaled CAUSA-joint (step-6 session) and, from the committed
        records, tighten-all, greedy by contribution, greedy largest band, exhaustive (tag A5
        records; the same files are in 20d9292's tree); CoCoME's implied common factor against
        f* = 0.3195338. MSL: the 62 scaled programs (step-6 session) with tighten-all from the
        previous run (4dfceb1). UncertainTree: a_e(lambda) = 0 and unchanged (from step 5).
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

COCOME_FSTAR = 0.3195338
TAG_A5 = 'tag icsa2027-eval A5 records (also in 20d9292)'
PREV_MSL = 'MSL run 4dfceb1 (msl-eval)'
STEP6 = 'A6 step-6 session'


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


def lp(cj):
    """The LP results of one CAUSA-joint record: decision, k, objective sum k, gamma."""
    k = cj.get('k') or cj.get('k_failed_prop1')
    return dict(decision=cj.get('status'), k=json.dumps(k, sort_keys=True) if k else '',
                objective_sum_k=cj.get('sum_k'), gamma=cj.get('gap'))


def padding(rec):
    """Padding share of a_e(lambda) at k = 1: sum_r |g_r| c_r / factor_r over sum_r |g_r| (w_r + c_r) / factor_r."""
    own = L(rec['sys']['owner']); g = L(rec['sys']['g'])
    by = {x['owner']: x for x in L(rec.get('lambda_split'))}
    pad = tot = Fr(0)
    for o, gi in zip(own, g):
        x = by.get(o)
        if x and x['split_ok']:
            a = abs(Fr(gi)) / Fr(x['factor'])
            c = p3_plan.padding_of(x)
            pad += a * c; tot += a * (Fr(x['w']) + c)
    return (float(pad / tot) if tot else None), float(pad)


def f_implied(rec, t):
    """The largest common factor f (every source and every t_r at f) at which the scaled
    r_hat <= eps verifies exactly (bisection on p3_plan.certify_k, 60 steps)."""
    a = p3_plan.atom_of(rec, t)
    a6, links, kept, why = p3_plan.scaled_atom(rec, t, a.sources())
    if a6 is None:
        return None, why
    allv = a6.sources(); lo = {x: 0.0 for x in allv}
    ok = lambda f: p3_plan.certify_k(a6, {x: f for x in allv}, lo, links)[0] is not None
    if ok(1.0):
        return 1.0, ''
    if not ok(0.0):
        return None, 'f = 0 does not verify'
    a_, b_ = 0.0, 1.0
    for _ in range(60):
        m = (a_ + b_) / 2
        a_, b_ = (m, b_) if ok(m) else (a_, m)
    return a_, ''


def main(tag, s6, msl_old, rules_csv, out):
    os.makedirs(out, exist_ok=True)
    root = os.path.normpath(os.path.join(HERE, '..', '..'))
    code = subprocess.run(['git', '-C', root, 'rev-parse', '--short=12', 'HEAD'], capture_output=True, text=True).stdout.strip() or 'no-git'
    dirty = subprocess.run(['git', '-C', root, 'status', '--porcelain'], capture_output=True, text=True).stdout.strip()
    code += ' DIRTY' if dirty else ''
    T = tasks_all(root)
    stop = []
    # ------------------------------------------------------------------ step 5
    t0 = time.perf_counter()
    s5 = []
    for planf in sorted(glob.glob(os.path.join(tag, '*', '*_plan.json'))):
        if os.sep + 'fixtures_rerun' + os.sep in planf:
            continue
        old, _ = plan(planf)
        info, st = jl(planf.replace('_plan.json', '_info.jsonl'))
        for tid, rec in info.items():
            p3_plan.MODE = 'scaled'
            new = json.loads(json.dumps(p3_plan.plan_task(rec, T[tid])))
            lam = bool(rec.get('a_lambda'))
            o, n = old[tid], new
            d = diff(o, n)
            lo_, ln_ = lp(o.get('causa_joint', {})), lp(n.get('causa_joint', {}))
            row = dict(set=os.path.relpath(planf, tag).replace('\\', '/').replace('_plan.json', ''), task=tid,
                       a_lambda_zero=int(not lam), decision_tag=lo_['decision'], decision_scaled=ln_['decision'],
                       k_equal=int(lo_['k'] == ln_['k']), objective_tag=lo_['objective_sum_k'], objective_scaled=ln_['objective_sum_k'],
                       gamma_tag=lo_['gamma'], gamma_scaled=ln_['gamma'], plan_record_diffs=len(d), fields=' '.join(d[:6]),
                       records_analysis=st[0], pin_ok=st[1], plan_code=code, mode='scaled')
            if not lam:
                row['verdict'] = 'identical' if not d else 'STOP: differs'
                if d:
                    stop.append('step 5: %s differs' % tid)
            else:
                ok = all(x in ('/causa_joint/a6_reason', '/causa_joint/remainder_mode') for x in d)
                row['verdict'] = 'remainder: no split in the tag records, fixed_fallback (scaled program in step 6)' if ok else 'remainder: OTHER DIFFERENCE'
            s5.append(row)
    dt = time.perf_counter() - t0
    write(os.path.join(out, 'step5_replan.csv'), s5, '# step 5 run time %.2f s for %d programs (Python only, no propagation)' % (dt, len(s5)))
    # ------------------------------------------------------------------ step 6 inputs
    info6, st6 = jl(os.path.join(s6, 'step6_info.jsonl'))
    ps, mode_s = plan(os.path.join(s6, 'step6_plan_scaled.json'))
    pf, mode_f = plan(os.path.join(s6, 'step6_plan_fixed.json'))
    rp, st_rp = jl(os.path.join(s6, 'step6_rprime.jsonl'))
    stamp6 = dict(analysis=st6[0], pin_ok=st6[1])
    # fixed-mode bit identity for R-WIND-1 and CoCoME RT
    fid = []
    tagi = {}; tagp = {}; tagr = {}
    for planf in glob.glob(os.path.join(tag, '*', '*_plan.json')):
        if os.sep + 'fixtures_rerun' + os.sep in planf:
            continue
        tagp.update(plan(planf)[0]); tagi.update(jl(planf.replace('_plan.json', '_info.jsonl'))[0])
        tagr.update(jl(planf.replace('_plan.json', '_runs.jsonl'))[0])
    SUBJ = ['v21/wind_turbine/R-WIND-1', 'cocome/RT']
    for tid in SUBJ:
        di = [x for x in diff(tagi[tid], info6[tid]) if not x.startswith('/lambda_split')]
        dp = diff(tagp[tid], pf[tid])
        v = 'identical' if not (di or dp) else 'STOP: differs'
        if di or dp:
            stop.append('step 6 fixed identity: %s' % tid)
        fid.append(dict(task=tid, info_diffs_excl_lambda_split=len(di), plan_diffs=len(dp), fields=' '.join((di + dp)[:8]),
                        verdict=v, mode='fixed', **stamp6, plan_code=code))
    write(os.path.join(out, 'step6_fixed_identity.csv'), fid)
    # ------------------------------------------------------------------ step 6 subjects
    subj = []
    for tid in SUBJ:
        p, r, rec = ps[tid], tagr[tid], info6[tid]
        b = r['bound']; R_e = L(p['R_e'])
        base = dict(task=tid, bound=b, r_e=rec['r_e'])
        cj = p['causa_joint']
        row = dict(base, strategy='CAUSA-joint, scaled remainder', source=STEP6, decision=cj['status'], mode=mode_s, **stamp6, plan_code=code)
        if cj['status'] == 'ok':
            q = rp.get(tid, {})
            row.update(k=json.dumps(cj['k'], sort_keys=True), t_r=json.dumps(cj.get('t'), sort_keys=True),
                       total_tightening=float(sum(1 - Fr(v) for v in cj['k'].values())),
                       certificate='exact: r_hat_cert %.12g <= eps, candidate %s; dual bound on sum k %.12g' % (cj['rhat_cert'], cj['candidate'], cj['sum_k_upper_bound']),
                       gamma=cj['gap'], gamma_nonneg=cj['gap_nonneg'], prop1_rows=cj.get('prop1_ii'),
                       r_prime=q.get('r_prime'), meets_bound=('yes' if q.get('meets') else 'no'))
        subj.append(row)
        rst = dict(source=TAG_A5, mode='fixed (no LP; re-propagation)')
        ta = r['tighten_all']
        row = dict(base, strategy='tighten-all', decision=ta['status'], **rst)
        if 'f_lo' in ta:
            row.update(k='all %.12g' % ta['f_lo'], total_tightening=len(R_e) * (1 - ta['f_lo']), r_prime=ta['value_at_lo'],
                       meets_bound='yes' if ta['value_at_lo'] <= b else 'no')
        subj.append(row)
        for nm, kk in (('greedy by contribution', 'greedy_contrib'), ('greedy largest band', 'greedy')):
            g = r.get(kk) or {}
            row = dict(base, strategy=nm, decision=g.get('status'), **rst)
            if 'cut' in g:
                k = {s: 0.0 for s in L(g.get('removed'))}; k[g['last']] = g['bisect']['f_lo']
                row.update(k=json.dumps(k, sort_keys=True), total_tightening=g['cut'], r_prime=g['value'],
                           meets_bound='yes' if g['resolved'] else 'no')
            subj.append(row)
        ex = r['exhaustive']; rem = {x['source']: x['value'] for x in L(r['removal'])}
        for sub in L(ex.get('subsets')) or [[]]:
            sub = L(sub)
            if len(sub) == 1:
                rpv, mb = rem[sub[0]], ('yes' if rem[sub[0]] <= b else 'no')
            else:
                rpv, mb = 'not recorded (minimal set size %d)' % len(sub), ''
            subj.append(dict(base, strategy='exhaustive', decision=ex['status'], k=' '.join(sub) + ' removed',
                             total_tightening=ex.get('size'), r_prime=rpv, meets_bound=mb, **rst))
        if tid == 'cocome/RT':
            f, why = f_implied(rec, T[tid])
            subj.append(dict(base, strategy='common factor implied by the scaled program', source=STEP6 + ' + this script (exact)',
                             decision=why or 'certified at f', k=('all %.12g' % f) if f is not None else '',
                             total_tightening=(len(R_e) * (1 - f)) if f is not None else '',
                             certificate='exact threshold f* = %.7f (phase2-design cocome_joint_exact.txt)' % COCOME_FSTAR,
                             mode=mode_s, **stamp6, plan_code=code))
    write(os.path.join(out, 'step6_subjects.csv'), subj)
    # ------------------------------------------------------------------ step 6 MSL
    rules = [r['rule_id'] for r in csv.DictReader(open(rules_csv, encoding='utf-8'))]
    prev, pst = jl(os.path.join(msl_old, 'msl_runs.jsonl'))
    msl = []
    for rid in rules:
        p, rec, old = ps[rid], info6[rid], prev[rid]
        cj = p['causa_joint']; ta = old['tighten_all']; nR = len(L(p['R_e']))
        ta_tt = nR * (1 - ta['f_lo']) if 'f_lo' in ta else None
        row = dict(rule=rid, eps=old['bound'], r_e=rec['r_e'], decision=cj['status'])
        if cj['status'] == 'ok':
            tt = float(sum(1 - Fr(v) for v in cj['k'].values())); tv = list((cj.get('t') or {}).values())
            q = rp.get(rid, {})
            row.update(total_tightening=tt, t_r_min=min(tv) if tv else None, t_r_max=max(tv) if tv else None,
                       gamma=cj['gap'], r_prime=q.get('r_prime'), meets_bound='yes' if q.get('meets') else 'no',
                       within_5pct_of_tighten_all=int(ta_tt is not None and abs(tt - ta_tt) <= 0.05 * ta_tt))
        row.update(tighten_all_k_prev=ta.get('f_lo'), tighten_all_tightening_prev=ta_tt,
                   source_scaled=STEP6, source_tighten_all=PREV_MSL + ' analysis ' + pst[0],
                   mode=mode_s, **stamp6, plan_code=code)
        msl.append(row)
    write(os.path.join(out, 'step6_msl.csv'), msl)
    # ------------------------------------------------------------------ UT and padding
    ut = [dict(task=r['task'], a_lambda_zero=r['a_lambda_zero'], verdict=r['verdict'], records_analysis=r['records_analysis'],
               pin_ok=r['pin_ok'], plan_code=code, mode='scaled') for r in s5 if r['task'].startswith('utree/')]
    write(os.path.join(out, 'step6_ut.csv'), ut)
    pad = []
    for tid, rec in info6.items():
        if rec.get('a_lambda'):
            sh, pv = padding(rec)
            pad.append(dict(task=tid, a_lambda=rec['a_lambda'], padding=pv, padding_share_of_a_lambda=sh, r_e=rec['r_e'],
                            padding_over_r_e=pv / rec['r_e'] if rec.get('r_e') else None, **stamp6, plan_code=code, mode='scaled'))
    write(os.path.join(out, 'padding.csv'), pad)
    # ------------------------------------------------------------------ steps 1 and 4, stamped per row
    a6 = os.path.dirname(os.path.normpath(s6))
    s1 = []
    f1 = os.path.join(a6, 'step1', 'a6_lemma_summary.csv')
    if os.path.exists(f1):
        lines = open(f1, encoding='utf-8').read().splitlines()
        st1 = stamp_of(lines[0])
        for r in csv.DictReader(l for l in lines if not l.startswith('#')):
            s1.append(dict(r, analysis=st1[0], pin_ok=st1[1], mode='n/a (lemma check: renewed propagation)'))
        fd = os.path.join(a6, 'step1', 'a6_mag_detail.csv')
        if os.path.exists(fd):
            dl = open(fd, encoding='utf-8').read().splitlines()
            std = stamp_of(dl[0])
            summ = [l for l in dl if l.startswith('# summary')]
            for r in s1:
                if r['subject'] == 'R-WIND-1' and summ:
                    r['d_breakdown'] = summ[0][2:] + ' (a6_mag_detail, analysis %s)' % std[0]
        write(os.path.join(out, 'step1_summary.csv'), s1)
        if any(r.get('stop_a') == '1' or r.get('viol_b') not in ('0', '', None) or r.get('viol_c') not in ('0', '', None) for r in s1):
            stop.append('step 1')
    s4 = []
    for m in ('scaled', 'fixed'):
        d4 = os.path.join(a6, 'l03_' + m)
        if not os.path.exists(os.path.join(d4, 'l03_plan.json')):
            continue
        pp, pm = plan(os.path.join(d4, 'l03_plan.json')); rr, rst4 = jl(os.path.join(d4, 'l03_runs.jsonl'))
        for tid, p in pp.items():
            cj, r = p['causa_joint'], rr[tid]
            s4.append(dict(task=tid, mode=pm, decision=cj['status'], k=json.dumps(cj.get('k')) if cj.get('k') else '',
                           t_r=json.dumps(cj.get('t')) if cj.get('t') else '', candidate=cj.get('candidate'), gamma=cj.get('gap'),
                           r_prime=(r.get('causa_joint') or {}).get('value'), meets_bound=(r.get('causa_joint') or {}).get('resolved'),
                           repropagation_optimum_k=(r.get('tighten_all') or {}).get('f_lo'), bound=r['bound'], r_e=r['baseline'],
                           analysis=rst4[0], pin_ok=rst4[1]))
    write(os.path.join(out, 'step4_l03.csv'), s4)
    dec = [m for m in msl if m['decision'] == 'ok']
    md = ['# A6 tables', '',
          'step 5: %d programs rebuilt in %.2f s; without remainder %d, identical %d; STOPs: %d' % (
              len(s5), dt, sum(r['a_lambda_zero'] for r in s5), sum(r['verdict'] == 'identical' for r in s5), len(stop)),
          'step 6 fixed identity: ' + '; '.join('%s %s' % (r['task'], r['verdict']) for r in fid),
          'MSL: decided %d of %d; r\' meets the bound %d of %d decided; scaled tightening within 5 %% of tighten-all %d of %d decided' % (
              len(dec), len(msl), sum(m.get('meets_bound') == 'yes' for m in dec), len(dec),
              sum(m.get('within_5pct_of_tighten_all') == 1 for m in dec), len(dec)),
          'padding share of a_e(lambda): max %s over %d programs' % (
              max((p['padding_share_of_a_lambda'] for p in pad if p['padding_share_of_a_lambda'] is not None), default=None), len(pad)),
          'STOPs: ' + ('; '.join(stop) if stop else 'none')]
    open(os.path.join(out, 'A6_tables.md'), 'w', encoding='utf-8', newline='\n').write('\n'.join(md) + '\n')
    print('\n'.join(md))
    sys.exit(2 if stop else 0)


if __name__ == '__main__':
    main(*sys.argv[1:6])
