"""Revision landscapes (pre-registered in eval_fix/phase3/LANDSCAPES_PREREG.md, 7be3e7f).

For each decided multi-source pair: a 41 x 41 slice through CAUSA-joint's k* over the two
sources with the largest 1 - k*_s. Each grid point has:
- r_hat: Eq. (counterfactual), the exact dual upper bound halved, with the LP value beside it;
- r_coef: ||g W(k)||_1, constraints ignored;
- the Proposition 1 flags.

usage: python p3_landscape.py <config.json>
  config: {"pairs": rq3_v21_pairs.csv (rq3_a3), "whatif": rq3_whatif/rq3_v21_pairs.csv,
           "sets": [[info.jsonl, plan.json, runs.jsonl], ...]}   later sets win per task
Writes <rule>.csv, <rule>_points.csv, <rule>.png and landscapes_summary.csv to $P3_OUT.
"""
import csv
import json
import os
import sys
from fractions import Fraction as Fr

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', 'eval', 'common'))
sys.path.insert(0, os.path.join(HERE, 'unreal'))
from prov import nocomment, stamp_line  # noqa: E402
from unreal import Atom, dual_bound, inner_lambdas, is_lambda  # noqa: E402

OUT = os.environ.get('P3_OUT') or os.path.join(HERE, 'out')
N = 41
GRID = [i / (N - 1) for i in range(N)]


def L(x):
    return x if isinstance(x, list) else ([] if x is None else [x])


def jl(f):
    return [json.loads(x) for x in nocomment(open(f, encoding='utf-8')) if x.strip()]


def tasks_of(f):
    d = json.load(open(f, encoding='utf-8'))
    T = d['tasks'] if isinstance(d, dict) and 'tasks' in d else d
    return {t['id']: t for t in L(T)}


def atom(rec, eps):
    s = rec['sys']
    g = L(s['g']); own = L(s['owner'])
    R = [L(r) for r in L(s['R'])]
    rhs = L(s['rhs']) if R else []
    return Atom('landscape', rec['element'], 'mag', 2 * Fr(eps), g, R, rhs, own), g, own, R, rhs


def rhat(a, k):
    """Return (exact dual upper bound / 2 as float, LP value / 2).

    k: {source: float}; sources not listed stay at 1.
    """
    kf = {o: k.get(o, 1.0) for o in a.owners if not is_lambda(o)}
    kq = {o: Fr(v) for o, v in kf.items()}
    ub, lpv = Fr(0), 0.0
    w = np.array([float(x) for x in a.w(kq)])
    for sg in a.sides:
        opts = inner_lambdas(a, sg, kf) + [[0.0] * len(a.A)]
        ub += min(dual_bound(a, sg, kq, l) for l in opts)
        if a.A:
            from scipy.optimize import linprog
            r = linprog(-sg * w, A_eq=np.array(a.A, float), b_eq=np.array(a.b, float),
                        bounds=[(-1, 1)] * len(a.cols), method='highs')
            lpv += -r.fun
        else:
            lpv += float(np.abs(w).sum())
    return float(ub / 2), lpv / 2


def rcoef(g, own, k):
    return float(sum(abs(Fr(gi) * Fr(k.get(o, 1.0) if not is_lambda(o) else 1)) for gi, o in zip(g, own)))


def main(cfg):
    C = json.load(open(cfg, encoding='utf-8'))
    pairs = list(csv.DictReader(nocomment(open(C['pairs'], encoding='utf-8'))))
    wi = {r['task']: r for r in csv.DictReader(nocomment(open(C['whatif'], encoding='utf-8')))}
    info, plan, runs = {}, {}, {}
    for fi, fp, fr in C['sets']:
        info.update({r['task']: r for r in jl(fi)})
        plan.update(tasks_of(fp))
        runs.update({r['task']: r for r in jl(fr)})
    summary = []
    for p in pairs:
        t = p['task']
        if p['single_source'] == '1':
            continue
        row = dict(task=t, rule=p['rule'], corpus=p['corpus'])
        if p['causa_joint_status'] != 'ok':
            summary.append(dict(row, status='not_decided (CAUSA-joint %s)' % p['causa_joint_status'])); continue
        rec, r, pl = info[t], runs[t], plan[t]
        eps = float(r['bound'])
        a, g, own, R, rhs = atom(rec, eps)
        # ---- Proposition 1 (ii), (iii): k-independent here (pre-registration)
        bad2 = [i for i, (x, b) in enumerate(zip(R, rhs))
                if len({own[j] for j, v in enumerate(x) if v != 0 and not is_lambda(own[j])}) > 1 or b != 0]
        lam = any(is_lambda(o) and gi != 0 for o, gi in zip(own, g)) or float(rec.get('a_lambda') or 0) != 0
        if bad2 or lam:
            summary.append(dict(row, status='skipped: ' + ('; '.join(
                (['(ii) unknown/fails: rows %s not single-source with rhs 0' % bad2] if bad2 else []) +
                (['(iii) fails: a nonlinear relation (lambda column, a_e(lambda) = %s)' % rec.get('a_lambda')] if lam else []))))); continue
        ks = {s: float(v) for s, v in r['causa_joint']['k'].items()}
        R_e = L(pl['R_e'])
        av = {s['name']: s['a'] for s in L(rec['sources'])}
        order = sorted(R_e, key=lambda s: (-(1 - ks.get(s, 1.0)), -av.get(s, 0), s))
        revised = [s for s in R_e if ks.get(s, 1.0) < 1]
        if len(revised) >= 2:
            s1, s2 = order[0], order[1]
        else:
            s1 = order[0] if revised else max(R_e, key=lambda s: (av.get(s, 0), s))
            s2 = sorted([s for s in R_e if s != s1], key=lambda s: (-av.get(s, 0), s))[0]
        others = {s: ks.get(s, 1.0) for s in R_e if s not in (s1, s2)}
        held_zero = sorted(s for s, v in others.items() if v == 0)
        # ---- grid
        G = []
        for k1 in GRID:
            for k2 in GRID:
                k = dict(others); k[s1] = k1; k[s2] = k2
                rh, rl = rhat(a, k)
                rc = rcoef(g, own, k)
                p1 = all(v > 0 for v in k.values() if v < 1)
                G.append(dict(k1=k1, k2=k2, r_hat=rh, r_hat_lp=rl, r_coef=rc, r_coef_minus_r_hat=rc - rh,
                              prop1_i='pass' if p1 else 'fail', prop1_ii='pass', prop1_iii='pass',
                              meets_bound_r_hat=int(rh <= eps), meets_bound_r_coef=int(rc <= eps)))
        # ---- points
        P = [dict(point='causa_joint', on_slice=1, k1=ks.get(s1, 1.0), k2=ks.get(s2, 1.0),
                  cut=float(p['causa_joint_cut']), detail='k* = ' + json.dumps(ks))]
        co = r['coef_joint']
        if co.get('status') == 'ok':
            kc = {s: float(v) for s, v in co['k'].items()}
            on = all(kc.get(s, 1.0) == v for s, v in others.items())
            P.append(dict(point='coef_joint', on_slice=int(on), k1=kc.get(s1, 1.0), k2=kc.get(s2, 1.0),
                          cut=float(co['cut']), detail=('' if on else 'off slice; ') + 'k = ' + json.dumps(kc)))
        else:
            P.append(dict(point='coef_joint', on_slice=0, detail='status ' + co.get('status', '')))
        w = wi[t]['whatif_source'].split()
        for s in w:
            on = s in (s1, s2) and all(v == 1.0 for v in others.values())
            P.append(dict(point='best_single_removal', on_slice=int(on), k1=0.0 if s == s1 else 1.0,
                          k2=0.0 if s == s2 else 1.0, cut=1.0,
                          detail=('' if on else 'off slice; ') + 'removes ' + s))
        decl = all(v == 1.0 for v in others.values())
        P.append(dict(point='as_declared' if decl else 'slice_corner_others_at_kstar', on_slice=1, k1=1.0, k2=1.0,
                      cut=float(sum(1 - v for v in others.values())), detail=''))
        for x in P:
            if 'k1' in x:
                kx = dict(others); kx[s1] = x['k1']; kx[s2] = x['k2']
                x['r_hat'], _ = rhat(a, kx); x['r_coef'] = rcoef(g, own, kx)
        # ---- write
        tag = p['rule']
        srcs = [C['pairs'], C['whatif']] + [s for st in C['sets'] for s in st]
        for name, data in ((tag + '.csv', G), (tag + '_points.csv', P)):
            keys = []
            for x in data:
                keys += [kk for kk in x if kk not in keys]
            with open(os.path.join(OUT, name), 'w', newline='', encoding='utf-8') as fh:
                fh.write(stamp_line(srcs, 'eval_fix/phase3_build/p3_landscape.py'))
                fh.write('# task=%s k1=%s k2=%s others_at_kstar=%s bound=%r\n' % (t, s1, s2, json.dumps(others), eps))
                wr = csv.DictWriter(fh, keys); wr.writeheader(); wr.writerows(data)
        plot(tag, t, s1, s2, eps, G, P, others, held_zero, stamp_line(srcs, 'eval_fix/phase3_build/p3_landscape.py'))
        md = max(abs(x['r_coef'] - x['r_hat']) for x in G)
        summary.append(dict(row, status='ok', k1_source=s1, k2_source=s2, n_R_e=len(R_e),
                            others_held_zero=' '.join(held_zero), causa_cut=float(p['causa_joint_cut']),
                            coef_cut=float(co['cut']) if co.get('status') == 'ok' else co.get('status'),
                            coef_on_slice=P[1]['on_slice'], max_abs_rcoef_minus_rhat=md,
                            max_rel_diff=md / float(r['baseline']), bound=eps, baseline=r['baseline'],
                            max_abs_rhat_ub_minus_lp=max(abs(x['r_hat'] - x['r_hat_lp']) for x in G),
                            prop1_i_fail_points=sum(x['prop1_i'] == 'fail' for x in G)))
    keys = []
    for x in summary:
        keys += [kk for kk in x if kk not in keys]
    with open(os.path.join(OUT, 'landscapes_summary.csv'), 'w', newline='', encoding='utf-8') as fh:
        fh.write(stamp_line([C['pairs']], 'eval_fix/phase3_build/p3_landscape.py'))
        wr = csv.DictWriter(fh, keys); wr.writeheader(); wr.writerows(summary)
    for x in summary:
        print(x)


def plot(tag, task, s1, s2, eps, G, P, others, held_zero, stamp):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    K = np.array(GRID)
    Z = np.array([x['r_hat'] for x in G]).reshape(N, N).T     # rows: k2, cols: k1
    Zc = np.array([x['r_coef'] for x in G]).reshape(N, N).T
    fig, ax = plt.subplots(figsize=(5.2, 4.4))
    im = ax.pcolormesh(K, K, Z, shading='nearest', cmap='Greys_r')
    fig.colorbar(im, ax=ax, label=r'$\hat r_e(k)$')
    ax.contour(K, K, Z, levels=[eps], colors='C0', linestyles='solid', linewidths=1.6)
    ax.contour(K, K, Zc, levels=[eps], colors='C1', linestyles='dashed', linewidths=1.4)
    F = np.array([x['prop1_i'] == 'fail' for x in G]).reshape(N, N).T
    if F.any():
        ax.contourf(K, K, F.astype(float), levels=[0.5, 1.5], hatches=['///'], colors='none')
    mk = {'causa_joint': ('o', 'C0'), 'coef_joint': ('s', 'C1'), 'best_single_removal': ('^', 'C2'),
          'as_declared': ('*', 'k'), 'slice_corner_others_at_kstar': ('*', 'k')}
    for x in P:
        if x.get('on_slice') and 'k1' in x:
            m, c = mk[x['point']]
            ax.plot(x['k1'], x['k2'], m, color=c, ms=9, mec='white', label=x['point'])
    ax.plot([], [], '-', color='C0', label=r'$\hat r_e=\varepsilon$')
    ax.plot([], [], '--', color='C1', label=r'$\|g W(k)\|_1=\varepsilon$')
    ax.set_xlabel('$k$(%s)' % s1); ax.set_ylabel('$k$(%s)' % s2)
    ax.set_title('%s; others at k*%s' % (task, (', held at 0: ' + ' '.join(held_zero)) if held_zero else ''), fontsize=8)
    ax.legend(fontsize=6, loc='lower right')
    fig.text(0.01, 0.005, stamp.strip('# \n')[:150], fontsize=4, color='grey')
    fig.tight_layout()
    fig.savefig(os.path.join(OUT, tag + '.png'), dpi=150)
    plt.close(fig)


if __name__ == '__main__':
    main(sys.argv[1])
