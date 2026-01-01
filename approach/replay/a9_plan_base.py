"""Amendment A9, Stage 2 (docs/amendments/A9.md): one round of the `refined` mode. The A8 shaped
program built on the export at a base k^up (p3_info of the scenario revised by k^up), in relative
factors kappa_s = k_s / k^up_s in [k_s^min / k^up_s, 1] (k^min = 0 here), with the objective
max sum_s k^up_s kappa_s (= min sum (1 - k_s)); width ratios, padding (factor 2) and linear
coefficients are the base's. Certificate as in A8 (u, t derived exactly; C2, then C3).

usage: python a9_plan_base.py <base info json> <task json> <kup json> <out json>
out: status, kappa, k (= k^up kappa, k of sources the program does not see = k^up), objective
sum (1 - k) over R_e, rhat_cert, candidate, sum_k_upper_bound (on sum k^up kappa), gap.
"""
import json
import os
import sys
from fractions import Fraction as Fr

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'adjust'))
import p3_plan  # noqa: E402


def main(recf, taskf, kupf, outf):
    rec = json.load(open(recf, encoding='utf-8'))
    t = json.load(open(taskf, encoding='utf-8'))
    kup = {k: float(v) for k, v in json.load(open(kupf, encoding='utf-8')).items()}
    R_e = p3_plan.as_list(rec['R_e'])
    out = dict(task=t['id'], R_e=R_e, kup=kup)
    if rec.get('D_status') != 'ok':
        out['status'] = 'element_undefined'
    else:
        a = p3_plan.atom_of(rec, t)
        srcs = a.sources()
        if a.lam:
            a8, shape, info, why = p3_plan.shaped_atom(rec, t, srcs)
        else:
            a8, shape, info, why = a, p3_plan.Shape([], []), [], 'no_remainder'
        if a8 is None:
            out.update(status='fixed_fallback', reason=why)
        else:
            real = [x for x in a8.sources() if not p3_plan.is_aux(x)]
            allv = sorted(set(a8.sources()) | {r['u'] for r in shape.rels})
            lo = {x: 0.0 for x in allv}
            W = {x: kup.get(x, 1.0) for x in real}
            kk, val, nlp, st, cand = p3_plan.solve_certified(a8, allv, lo, real, retry=True, links=shape, weights=W)
            out.update(lps=nlp, candidate=cand, relations=info)
            if kk is None or st not in ('ok',):
                out['status'] = st if kk is None else 'no_certificate'
            else:
                kap = {x: kk[x] for x in real}
                k = {s: (float(Fr(kup.get(s, 1.0)) * Fr(kap[s])) if s in kap else kup.get(s, 1.0)) for s in R_e}
                ub, n3 = p3_plan.dual_upper_bound(a8, allv, lo, real, shape, W)
                sw = sum((Fr(W[x]) * Fr(kap[x]) for x in real), Fr(0))
                out.update(status='ok', kappa=kap, k=k, objective=float(sum(1 - Fr(v) for v in k.values())),
                           u={x[len(p3_plan.U_PREFIX):]: kk[x] for x in allv if x.startswith(p3_plan.U_PREFIX)},
                           t={x[len(p3_plan.T_PREFIX):]: kk[x] for x in allv if x.startswith(p3_plan.T_PREFIX)},
                           rhat_cert=(float(val) / 2 if a8.kind == 'mag' else float(Fr(rec['sys']['c']) + val)),
                           sum_k_upper_bound=float(ub), gap=float(ub - sw), gap_nonneg=bool(ub >= sw))
                out['lps'] += n3
    json.dump(out, open(outf, 'w', encoding='utf-8'), indent=1)
    print(out['status'])


if __name__ == '__main__':
    main(*sys.argv[1:5])
