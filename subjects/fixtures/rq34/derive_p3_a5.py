"""A5 (pre-registered in eval_fix/phase3/A5_GREEDY_CONTRIB_PREREG.md): adds Q11_running_example
and the greedy_contrib expectations ADDITIVELY to EXPECTED.json. derive_p3.py is not re-run
(it would overwrite the A4c/A4d amendments); only its helpers are reused, without executing it.
"""
import importlib.util
import json
import os
from fractions import Fraction as F

HERE = os.path.dirname(os.path.abspath(__file__))


def helpers():
    """Load derive_p3's helper functions without running its module body."""
    src = open(os.path.join(HERE, 'derive_p3.py'), encoding='utf-8').read()
    head = src[:src.index('SC, EX = {}, {}')]
    ns = {'__file__': os.path.join(HERE, 'derive_p3.py')}
    exec(compile(head, 'derive_p3_helpers', 'exec'), ns)
    tail = src[src.index('def enc(x):'):]
    exec(compile(tail[:tail.index('json.dump(enc(EX)')], 'derive_p3_enc', 'exec'), ns)
    return ns


D = helpers()
TGT = lambda n: D['band'](n, 0, [100], cat="derived")     # noqa: E731

fid = 'Q11_running_example'
sc = D['scenario'](fid,
    [("M1", [D['band']("q", 20, [4]), D['band']("u", 6, [F(3, 4)]), D['band']("n", 6, [F(1, 2)])]),
     ("M2", [TGT("delta")]), ("M3", [TGT("T")])],
    D['affine']("D", "delta", [("q", F(1, 2))], "delta = 0.5*q")
    + D['affine']("E", "T", [("n", 1), ("u", 2), ("q", 1), ("delta", 1)], "T = n + 2u + q + delta"),
    [{"id": "C1", "sources": ["q", "n"], "rho": 1, "sign": -1}])
json.dump(sc, open(os.path.join(HERE, fid + '.json'), 'w'), indent=1)

p = os.path.join(HERE, 'EXPECTED.json')
E = json.load(open(p, encoding='utf-8'))
E[fid] = D['enc'](dict(
    element="T", eps=5, r_e=7.0, R_e=["n", "q", "u"], a_e={"q": 6.0, "u": 1.5, "n": 0.5},
    rel_band={"q": 0.2, "u": 0.125, "n": F(1, 12)},
    removal={"q": 2.0, "u": 5.5, "n": 7.5},
    arm1={"causa": dict(choice=["q"], r=2.0, resolved=1),
          "largest_band": dict(choice=["q"], r=2.0, resolved=1),
          "affine": dict(choice=["q"], r=2.0, resolved=1),
          "causa_secondary": dict(k=F(2, 3), r=5.0, resolved=1)},
    arm2={"causa_joint": dict(k={"q": F(2, 3), "u": 1, "n": 1}, rhat=5.0, r=5.0, resolved=1, cut=F(1, 3), revised=1, models=1),
          "coef_joint": dict(k={"q": 0.5, "u": 1, "n": 1}, r=4.0, resolved=1, cut=0.5, revised=1, models=1),
          "tighten_all": dict(f=F(5, 7), resolved=1, cut=F(6, 7)),
          "exhaustive": dict(size=1, subsets=[["q"]], props=4),
          "greedy_lb": dict(order=["q", "u", "n"], removed=[], last="q", k_last=F(2, 3), cut=F(1, 3), revised=1, resolved=1),
          "greedy_contrib": dict(order=["q", "u", "n"], removed=[], last="q", k_last=F(2, 3), cut=F(1, 3), revised=1, resolved=1)},
    derivation="Paper Sec. 4.5 checkout variant: g_T = (q 6 = 4*(1+0.5), u 1.5, n 0.5), xi_n = -xi_q, "
               "r = |6 - 0.5| + 1.5 = 7. Removing n gives 6 + 1.5 = 7.5 > 7 (removal increases r). CAUSA-joint "
               "k_q = 2/3; ablation k_q = 0.5 (r' 4.0); tighten-all 7f <= 5; greedy (band and contribution) q last at 2/3."))
G = {"Q01_basic": dict(order=["a", "d", "b"], removed=[], last="a", k_last=0.5, cut=0.5, revised=1, resolved=1),
     "Q02_coupling_reversal": dict(order=["s1", "s2", "t"], removed=["s1", "s2"], last="t", k_last=0.8, cut=2.2,
                                   revised=3, resolved=1),
     "Q10_codeviating_rounding": dict(order=["s1", "s2", "t"], removed=[], last="s1", k_last=0.75, cut=0.25,
                                      revised=1, resolved=1, status="non_monotone")}
for k, v in G.items():
    E[k].setdefault('arm2', {})['greedy_contrib'] = v
json.dump(E, open(p, 'w', encoding='utf-8'), indent=1)
print('Q11 written; greedy_contrib expectations: Q01, Q02, Q10, Q11')
