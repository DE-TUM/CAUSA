"""Amendment A8, step 0: every nonlinear relation of the committed exports (tag icsa2027-eval) as
class T (CORA Taylor model of order 1) or M (min/max secant model); for M the kink value, the
argument that carries it, and d = argument at the input centres - kink. Rows carry the export stamp.

usage: python classes_step0.py <repository root> <out csv>
"""
import csv
import json
import os
import re
import sys

SRC = [('corpus v2.1', 'results_v21/v21/v21_nl.jsonl'), ('CoCoME', 'results_v21/regr/subjects_nl.jsonl'),
       ('MSL', 'results_v21/regr/msl_nl.jsonl'), ('fixtures (Phase 2)', 'results_v21/fixtures_final/fixtures_nl.jsonl')]


def main(root, outf):
    rows = []
    for subj, f in SRC:
        lines = open(os.path.join(root, f), encoding='utf-8').read().splitlines()
        m = re.search(r'analysis=(\S+).*?pin_ok=([01])', lines[0])
        for l in lines:
            if not l.startswith('{'):
                continue
            j = json.loads(l); e = j['expr_safe']
            cls = 'M' if re.search(r'\b(min|max)\s*\(', e) else 'T'
            H = j['hull']; H = H if isinstance(H[0], list) else [H]
            C = [(a + b) / 2 for a, b in H]
            kink = carrier = d = ''
            if cls == 'M':
                mm = re.match(r'^\s*(min|max)\s*\((.*),\s*([-+0-9.eE]+)\s*\)\s*$', e)
                if mm:
                    kink, carrier = float(mm.group(3)), mm.group(2)
                    d = eval(carrier.replace('^', '**'), {'__builtins__': {}}, dict(zip(j['in_safe'], C))) - kink
                else:
                    kink, carrier = 'not a constant', e
            rows.append(dict(subject=subj, label=j['label'], element=j['element'], relation=j['key'].split('||', 1)[1],
                             cls=cls, inputs=' '.join(j['inputs']), kink=kink, kink_carried_by=carrier,
                             d_centre_minus_kink=d, source=f, analysis=m.group(1), pin_ok=m.group(2)))
    with open(outf, 'w', newline='', encoding='utf-8') as fo:
        w = csv.DictWriter(fo, list(rows[0]), lineterminator='\n'); w.writeheader(); w.writerows(rows)
    print('relations %d: T %d, M %d' % (len(rows), sum(r['cls'] == 'T' for r in rows), sum(r['cls'] == 'M' for r in rows)))


if __name__ == '__main__':
    main(*sys.argv[1:3])
