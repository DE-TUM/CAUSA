"""A12 task 2: attribution accuracy. Reads records only; no propagation.

usage: python a12_attribution.py <out dir>
Corpus (tag icsa2027-eval, results_v21/a5/{subjects,v21}): the 16 multi-source pairs (v2/ and v21/ tasks
with n_R_e != 1 in rq3_arm1.csv, as figsrc/make_fig_data.py), every reachable source s (R_e):
  predicted = (r_e - r_hat_e(k)) / r_e, k_s = 0 and the other sources 1; r_hat_e from Eq. (7), the
              counterfactual (eval_fix/phase3_build/p3_landscape.rhat: exact dual upper bound / 2) on the
              element's recorded system (info: g, owners, constraint rows); remainder columns held at 1
  measured  = (r_e - r'_e) / r_e, r'_e the recorded re-propagation with k_s = 0 (runs: removal)
  separable = no constraint row of Xi_e has nonzero entries in the columns of two different sources
  nonlinear = the element's system has a remainder column (a_lambda > 0)
Modelica (msl-eval 4dfceb1, eval_fix/msl_eval/out_v021: msl_info.jsonl, msl_runs.jsonl; 62 rules):
  largest contribution a_e(s) against the largest measured single-removal effect (r_e - r'_e).
Any mismatch between records (source sets; run baseline vs info r_e) is a STOP (exit 2).
Writes <out>/attribution.csv, <out>/msl_single_source.csv, <out>/attribution_summary.csv.
"""
import csv
import io
import json
import os
import subprocess
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..'))
sys.path.insert(0, os.path.join(ROOT, 'approach', 'adjust'))
sys.path.insert(0, os.path.join(ROOT, 'eval', 'common'))
import causa_root  # noqa: E402
import p3_landscape as pl  # noqa: E402

TAG = 'icsa2027-eval'
MSL_REF = '4dfceb1'
MSL = 'eval_fix/msl_eval/out_v021/'
STOPS = []


def git(*a):
    return subprocess.check_output(['git', '-C', ROOT] + list(a)).decode('utf-8')


def show(ref, p):
    return causa_root.record(ref, p)   # CAUSA: the copied record


def stamp(t):
    return next((l for l in t.splitlines() if l.startswith('#')), '(no stamp)').lstrip('# ')


def jl(t):
    return [json.loads(x) for x in t.splitlines() if x.startswith('{')]


def label(task):
    r = task.split('/')[-1]
    return r[2:] if r.startswith('R-') else r


def separable(sysrec):
    own = pl.L(sysrec.get('owner'))
    for row in pl.L(sysrec.get('R')):
        if len({own[j] for j, v in enumerate(pl.L(row)) if v != 0}) > 1:
            return False
    return True


def write(path, rows, head):
    with open(path, 'w', newline='', encoding='utf-8') as f:
        f.write(''.join('# %s\n' % h for h in head))
        w = csv.DictWriter(f, list(rows[0]), lineterminator='\n'); w.writeheader(); w.writerows(rows)


def main(out):
    os.makedirs(out, exist_ok=True)
    try:
        code = git('rev-parse', '--short=12', 'HEAD').strip()
        dirty = git('status', '--porcelain').strip()
    except (OSError, subprocess.CalledProcessError):   # a plain copy without .git (the unpacked zip)
        code, dirty = 'no-git', ''
    head = ['A12 task 2 at %s%s; records:' % (code, '+dirty' if dirty else '')]
    info, runs, a1 = {}, {}, []
    for s in ('subjects', 'v21'):
        for p in causa_root.record_list(TAG, 'results_v21/a5/%s' % s):
            if p.endswith('_info.jsonl') or p.endswith('_runs.jsonl'):
                t = show(TAG, p); head.append('  %s:%s  %s' % (TAG, p, stamp(t)))
                for j in jl(t):
                    (info if p.endswith('_info.jsonl') else runs)[j['task']] = j
        t = show(TAG, 'results_v21/a5/%s/rq3_arm1.csv' % s)
        a1 += list(csv.DictReader(io.StringIO('\n'.join(l for l in t.splitlines() if not l.startswith('#')))))
    corpus = sorted({r['task'] for r in a1 if r['task'].startswith(('v2/', 'v21/')) and r['n_R_e'] != '1'})
    rows = []
    for t in corpus:
        I, R = info[t], runs[t]
        Re = pl.L(I['R_e']); rm = {x['source']: x['value'] for x in R['removal']}
        if set(Re) != set(rm) or set(Re) != {s['name'] for s in I['sources']}:
            STOPS.append('%s: source sets differ' % t); continue
        if R['baseline'] != I['r_e']:
            STOPS.append('%s: run baseline %r != info r_e %r' % (t, R['baseline'], I['r_e']))
        r_e = I['r_e']
        a, g, own, Rw, rhs = pl.atom(I, 1.0)
        sep, nl = separable(I['sys']), I['a_lambda'] > 0
        for s in sorted(Re):
            rh = pl.rhat(a, {o: (0.0 if o == s else 1.0) for o in Re})[0]
            pr, me = (r_e - rh) / r_e, (r_e - rm[s]) / r_e
            rows.append(dict(pair=label(t), task=t, source=s, r_e=repr(r_e), r_hat_ks0=repr(rh), r_prime=repr(rm[s]),
                             predicted=repr(pr), measured=repr(me), abs_diff=repr(abs(pr - me)),
                             separable=int(sep), nonlinear=int(nl)))
    write(os.path.join(out, 'attribution.csv'), rows, head)
    # ---------------- Modelica
    ti, tr = show(MSL_REF, MSL + 'msl_info.jsonl'), show(MSL_REF, MSL + 'msl_runs.jsonl')
    mh = head[:1] + ['  %s:%smsl_info.jsonl  %s' % (MSL_REF, MSL, stamp(ti)), '  %s:%smsl_runs.jsonl  %s' % (MSL_REF, MSL, stamp(tr))]
    MI = {j['task']: j for j in jl(ti)}; MR = {j['task']: j for j in jl(tr)}
    ms = []
    for t in sorted(MR):
        I, R = MI[t], MR[t]
        rm = {x['source']: x['value'] for x in R['removal']}
        ca = {s['name']: s['a'] for s in I['sources']}
        if set(rm) != set(ca):
            STOPS.append('%s: source sets differ' % t); continue
        if R['baseline'] != I['r_e']:
            STOPS.append('%s: run baseline %r != info r_e %r' % (t, R['baseline'], I['r_e']))
        eff = {s: R['baseline'] - rm[s] for s in rm}
        top_a = max(ca, key=lambda s: (ca[s], s)); top_m = max(eff, key=lambda s: (eff[s], s))
        ties_a = sorted(s for s in ca if ca[s] == ca[top_a]); ties_m = sorted(s for s in eff if eff[s] == eff[top_m])
        hit = int(bool(set(ties_a) & set(ties_m)))
        ms.append(dict(rule=t, n_sources=len(ca), largest_contribution_source=' '.join(ties_a), a_largest=repr(ca[top_a]),
                       most_effective_source=' '.join(ties_m), a_most_effective=repr(ca[top_m]),
                       effect_largest_contribution=repr(eff[top_a]), effect_most_effective=repr(eff[top_m]),
                       r_e=repr(I['r_e']), agree=hit))
    write(os.path.join(out, 'msl_single_source.csv'), ms, mh)
    # ---------------- summary
    M = [r for r in rows if r['separable'] and not r['nonlinear']]
    rest = [r for r in rows if not (r['separable'] and not r['nonlinear'])]
    S = [('N removals (corpus, %d pairs)' % len(corpus), len(rows)),
         ('M removals on separable affine pairs (%d pairs)' % len({r['pair'] for r in M}), len(M)),
         ('X max |difference| on M', max(float(r['abs_diff']) for r in M)),
         ('rest: removals (%s)' % ' '.join(sorted({r['pair'] for r in rest})), len(rest)),
         ('rest: max |difference|', max(float(r['abs_diff']) for r in rest) if rest else ''),
         ('Y Modelica rules where the largest contribution is the most effective single removal', '%d of %d' % (sum(m['agree'] for m in ms), len(ms))),
         ('STOP', ' | '.join(STOPS) or 'none')]
    write(os.path.join(out, 'attribution_summary.csv'), [dict(quantity=k, value=v) for k, v in S], head + mh[1:])
    for k, v in S:
        print('%s: %s' % (k, v))
    for m in ms:
        if not m['agree']:
            print('miss', m['rule'], m['largest_contribution_source'], m['a_largest'], m['most_effective_source'], m['a_most_effective'])
    sys.exit(2 if STOPS else 0)


if __name__ == '__main__':
    main(sys.argv[1])
