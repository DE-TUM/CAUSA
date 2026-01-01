"""Amendment A9, Stage 3 rule (i), empirical check (the code-path confirmation is in A9.md): on the
Stage-1 draws, r_e(k) (hw of D_e, replayed) against L_lin(k) = sum_s |g_{e,s}(1)| k_s, the
half-width of the k = 1 linear part over the source columns.

usage: python a9_llin_check.py <tape dir> <out csv>
Per subject: the smallest r_e - L_lin and (r_e - L_lin) / r_e over the draws, and the sum of the
remainder factors at e at k = 1 (the margin the code-path argument relies on). Rows carry the stamp.
"""
import csv
import glob
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', '..', 'approach', 'replay'))
import replay as RP  # noqa: E402
from a9_agreement import L, load_tape  # noqa: E402


def main(tdir, outf):
    rows, stamp = [], ''
    for tf in sorted(glob.glob(os.path.join(tdir, '*_tape.json')), key=lambda p: int(os.path.basename(p).split('_')[0])):
        T = load_tape(tf); stamp = stamp or T.get('stamp', '')
        Dr = json.load(open(tf.replace('_tape.json', '_draws.json'), encoding='utf-8'))
        r1 = RP.replay(T, {})
        src_cols = {}
        for e in T['elements'].values():
            if e['kind'] == 'root_band':
                for c in e['Gcols']:
                    src_cols[c] = e['symbol']
        g1 = r1['g_target']
        lam1 = sum(abs(v) for c, v in g1.items() if c not in src_cols)
        mn, mnr = float('inf'), float('inf')
        for d in L(Dr['draws']):
            kv = dict(zip(L(Dr['R_e']), L(d['k'])))
            r = RP.replay(T, kv)
            hw = (r['D'][1] - r['D'][0]) / 2
            llin = sum(abs(v) * kv.get(src_cols[c], 1.0) for c, v in g1.items() if c in src_cols)
            mn = min(mn, hw - llin); mnr = min(mnr, (hw - llin) / hw)
        rows.append(dict(task=T['task'], draws=len(L(Dr['draws'])), min_r_e_minus_L_lin=mn, min_rel=mnr,
                         remainder_factors_at_k1=lam1, holds_on_draws=int(mn >= 0), stamp=stamp))
        print(rows[-1])
    with open(outf, 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, list(rows[0]), lineterminator='\n'); w.writeheader(); w.writerows(rows)


if __name__ == '__main__':
    main(*sys.argv[1:3])
