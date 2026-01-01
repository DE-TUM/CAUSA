"""audit-v21: implementation A (MATLAB) vs B (Python) on one run's mutants, row by row, stamped.

usage: python audit/tools/compare_py_run.py DIR
Reads DIR/mutants_arr.csv + DIR/mutants_ret.csv (A, the committed MATLAB outputs) and DIR/py_mutants.csv (B),
compares every (mutant file, rule) with compare_impl.compare (status; reasons if undefined; group, MUS set,
equivalence class and decision if defined; labels normalised only), and writes DIR/compare_py_mutants.csv:
one row per compared rule, agree = 1 if no field differs, else 0 with the differing fields. No MATLAB.
"""
import csv, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import provenance
from compare_impl import compare


def main(d):
    d = os.path.abspath(d)
    rel = lambda n: os.path.relpath(os.path.join(d, n), provenance.ROOT).replace('\\', '/')
    names = ['mutants_arr.csv', 'mutants_ret.csv', 'py_mutants.csv']
    stamp = provenance.stamp_line(__file__, [rel(n) for n in names])
    a = provenance.rows(os.path.join(d, names[0])) + provenance.rows(os.path.join(d, names[1]))
    b = provenance.rows(os.path.join(d, names[2]))
    out, n, nd = compare('mutants', a, b, lambda r: ('', r['scenario'], r['rule_id']),
                         lambda r: ('', r['file'], r['rule_id']), True)
    per = {}
    for run, _, rs, rid, field, va, vb in out:
        p = per.setdefault((rs, rid), [])
        if field:
            p.append(f'{field}: A={va} B={vb}')
    with open(os.path.join(d, 'compare_py_mutants.csv'), 'w', newline='', encoding='utf-8') as f:
        f.write(stamp + '\n')
        w = csv.writer(f, lineterminator='\n')
        w.writerow(['mutant', 'rule_id', 'agree', 'differences'])
        for (rs, rid), diffs in sorted(per.items()):
            w.writerow([rs, rid, 0 if diffs else 1, ' ; '.join(diffs)])
    print(f'rules compared {n}, agree {n - nd}, differ {nd}')
    for (rs, rid), diffs in sorted(per.items()):
        if diffs:
            print('  DIFF', rs, rid, diffs)


if __name__ == '__main__':
    sys.exit(main(sys.argv[1]))
