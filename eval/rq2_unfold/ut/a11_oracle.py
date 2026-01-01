"""A11 step 2: the independent oracle's interval for the clearance `overlap`, beside the module's D_e.

usage: python a11_oracle.py <results/a11 dir>
Oracle: tools/oracle_cz3.py (no MATLAB, no MMSCORE code, no CORA), run(sc) on the UncertainTree
violating configuration; D = (D_lo, D_hi) of `overlap`. Module: <dir>/unfold_module.json
(a11_ut_thread.m). Writes <dir>/unfold.csv: lo, hi, centre, half-width for both, to full precision
(repr / %.17g), and the relative difference |module - oracle| / |oracle| (0 where both are 0).
"""
import csv
import json
import os
import subprocess
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..'))
sys.path.insert(0, os.path.join(ROOT, 'eval', 'rq2_unfold', 'oracle'))
import oracle_cz3 as v3  # noqa: E402

FILE = 'subjects/uncertaintree/utree_cps4DiscreteAndContinousUncertaintyTest_mms.json'


def rel(m, o):
    return 0.0 if m == o else abs(m - o) / abs(o) if o != 0 else float('inf')


def main(d):
    try:
        code = subprocess.check_output(['git', '-C', ROOT, 'rev-parse', '--short=12', 'HEAD'],
                                       stderr=subprocess.DEVNULL).decode().strip()
        dirty = subprocess.check_output(['git', '-C', ROOT, 'status', '--porcelain']).decode().strip()
    except (OSError, subprocess.CalledProcessError):   # a plain copy without .git (the unpacked zip)
        code, dirty = 'no-git', ''
    scs = v3.load(os.path.join(ROOT, FILE))
    assert len(scs) == 1, len(scs)
    res, dropped = v3.run(scs[0])
    row = {e: (blo, bhi, st, dlo, dhi) for (e, blo, bhi, st, dlo, dhi) in res}['overlap']
    blo, bhi, st, olo, ohi = row
    M = json.load(open(os.path.join(d, 'unfold_module.json'), encoding='utf-8'))
    mlo, mhi = float(M['D_lo']), float(M['D_hi'])
    vals = [('D_lo', mlo, olo), ('D_hi', mhi, ohi), ('centre', (mlo + mhi) / 2, (olo + ohi) / 2),
            ('half_width', (mhi - mlo) / 2, (ohi - olo) / 2)]
    with open(os.path.join(d, 'unfold.csv'), 'w', newline='', encoding='utf-8') as f:
        f.write('# oracle tools/oracle_cz3.py at %s%s; oracle status %s, dropped %s\n' % (code, '+dirty' if dirty else '', st, sorted(dropped)))
        f.write('# module unfold_module.json provenance %s\n' % json.dumps(M['provenance'], sort_keys=True))
        w = csv.writer(f, lineterminator='\n')
        w.writerow(['quantity', 'module', 'oracle', 'rel_diff'])
        for q, m, o in vals:
            w.writerow([q, repr(m), repr(o), repr(rel(m, o))])
            print('%-10s module %r  oracle %r  rel %r' % (q, m, o, rel(m, o)))
    print('oracle status', st, 'B', blo, bhi)


if __name__ == '__main__':
    main(sys.argv[1])
