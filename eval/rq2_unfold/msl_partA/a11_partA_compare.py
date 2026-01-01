"""A11 step 6: compare the Part A rerun (results/a11/msl_partA, stamp at tag icsa2027-eval-a9) with the
msl-eval record (4dfceb1: eval_fix/msl_eval/out_v021/msl_states.csv and msl_partA.csv).

usage: python a11_partA_compare.py <results/a11/msl_partA dir>
Every field of every row is compared as text (bitwise for the %.17g / repr numbers); rows keyed by
(system, symbol) for msl_states.csv and (system, element) for msl_partA.csv. Writes
<dir>/partA_compare.csv (one row per differing field, or a single 'none' row) and prints the counts.
"""
import csv
import io
import os
import subprocess
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..'))
sys.path.insert(0, os.path.join(ROOT, 'eval', 'common'))
import causa_root  # noqa: E402
REF = '4dfceb1'
REC = 'eval_fix/msl_eval/out_v021/'


def rows(text):
    lines = [l for l in text.splitlines() if not l.startswith('#')]
    stamp = next((l for l in text.splitlines() if l.startswith('#')), '(no stamp)')
    return list(csv.DictReader(io.StringIO('\n'.join(lines)))), stamp


def main(d):
    out, summary = [], []
    for name, key in (('msl_states.csv', ('system', 'symbol')), ('msl_partA.csv', ('system', 'element'))):
        new, sn = rows(open(os.path.join(d, name), encoding='utf-8').read())
        old, so = rows(causa_root.record(REF, REC + name))   # CAUSA: the copied record
        N = {tuple(r[k] for k in key): r for r in new}
        O = {tuple(r[k] for k in key): r for r in old}
        nd = 0
        for k in sorted(set(N) | set(O)):
            if k not in N or k not in O:
                out.append([name, '|'.join(k), 'row', 'present' if k in O else 'absent', 'present' if k in N else 'absent']); nd += 1
                continue
            for f in O[k]:
                if O[k][f] != N[k].get(f):
                    out.append([name, '|'.join(k), f, O[k][f], N[k].get(f)]); nd += 1
        summary.append('%s: %d rows rerun, %d rows record, %d differing fields; rerun %s; record %s' % (name, len(N), len(O), nd, sn, so))
    with open(os.path.join(d, 'partA_compare.csv'), 'w', newline='', encoding='utf-8') as f:
        for s in summary:
            f.write('# %s\n' % s)
        w = csv.writer(f, lineterminator='\n')
        w.writerow(['file', 'key', 'field', 'record_4dfceb1', 'rerun_a9'])
        w.writerows(out or [['none', '', '', '', '']])
    for s in summary:
        print(s)
    for r in out[:20]:
        print(r)


if __name__ == '__main__':
    main(sys.argv[1])
