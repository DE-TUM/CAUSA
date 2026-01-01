"""Amendment A6, step 0 (docs/amendments/A6.md): the remainder model audit, from the committed
per-relation exports of tag icsa2027-eval (no new run). One row per nonlinear relation: Taylor
order, how its bound is computed, g_c, the width-independent term tau |g_c|, the linear part tau
sum |coef|, the raw half-width, the factor, and the share of tau |g_c| in the factor (below that
t the bound does not shrink by t). Rows carry the export's stamp.

usage: python audit_step0.py <repository root> <out csv>
"""
import csv
import json
import os
import re
import sys

SRC = [('corpus v2.1', 'results_v21/v21/v21_nl.jsonl'), ('CoCoME', 'results_v21/regr/subjects_nl.jsonl'),
       ('MSL', 'results_v21/regr/msl_nl.jsonl'), ('fixtures (Phase 2)', 'results_v21/fixtures_final/fixtures_nl.jsonl')]


def L(x):
    return x if isinstance(x, list) else [x]


def main(root, outf):
    rows = []
    for subj, f in SRC:
        lines = open(os.path.join(root, f), encoding='utf-8').read().splitlines()
        m = re.search(r'analysis=(\S+)( \(DIRTY WORKING TREE\))?.*?pin_ok=([01])', lines[0])
        for l in lines:
            if not l.startswith('{'):
                continue
            j = json.loads(l)
            tau, gc, fac, rr = j['tau'], j['g_c'], j['factor'], j['rem_raw']
            mm = 'min' in j['expr_safe'] or 'max' in j['expr_safe']
            rows.append(dict(subject=subj, label=j['label'], element=j['element'], relation=j['key'].split('||', 1)[1],
                             order=1, method=('interval hull, secant linear part, outward rounding (oiv)' if mm else 'CORA taylm order 1, bnb'),
                             bound='[rlo, rhi] +- tau*M, M = |g_c| + sum|coef| + max|rlo|,|rhi|' + (' ; rlo, rhi outward-rounded' if mm else ''),
                             tau=tau, g_c=gc, const_term=tau * abs(gc), linear_term=tau * sum(abs(c) for c in L(j['coef'])),
                             raw_halfwidth=(rr[1] - rr[0]) / 2, factor=fac, const_share=(tau * abs(gc) / fac) if fac > 0 else '',
                             source=f, analysis=(m.group(1) + (' DIRTY' if m.group(2) else '')) if m else '?', pin_ok=m.group(3) if m else '?'))
    with open(outf, 'w', newline='', encoding='utf-8') as fo:
        w = csv.DictWriter(fo, list(rows[0]), lineterminator='\n'); w.writeheader(); w.writerows(rows)
    print('relations %d; with tau|g_c| > 0: %d' % (len(rows), sum(r['const_term'] > 0 for r in rows)))


if __name__ == '__main__':
    main(*sys.argv[1:3])
