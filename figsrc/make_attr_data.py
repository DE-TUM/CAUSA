"""Data for the left panel of rq_panels (A12 task 3): one row per corpus removal from
results/a12/attribution.csv (eval_fix/a12/a12_attribution.py). x = measured, y = predicted removal
effect, both relative to r_e; separable and nonlinear flags as recorded. No value is typed in.

usage: python make_attr_data.py <results/a12/attribution.csv>   (run from figsrc/; writes data/rq_attr.csv)
"""
import csv
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
OUTD = os.path.join(HERE, '..', 'results', 'rq3_score', 'figures', 'data')   # CAUSA: generated figure data


def main(path):
    lines = open(path, encoding='utf-8').read().splitlines()
    head = [l for l in lines if l.startswith('#')]
    rows = list(csv.DictReader(l for l in lines if not l.startswith('#')))
    os.makedirs(OUTD, exist_ok=True)
    with open(os.path.join(OUTD, 'rq_attr.csv'), 'w', newline='', encoding='utf-8') as f:
        f.write('\n'.join(head) + '\n# from results/a12/attribution.csv\n')
        f.write('pair source measured predicted separable nonlinear\n')
        for r in rows:
            f.write('%s %s %s %s %s %s\n' % (r['pair'], r['source'], r['measured'], r['predicted'], r['separable'], r['nonlinear']))
    print('rows: %d (separable %d, nonlinear %d)' % (len(rows), sum(r['separable'] == '1' for r in rows), sum(r['nonlinear'] == '1' for r in rows)))


if __name__ == '__main__':
    main(sys.argv[1])
