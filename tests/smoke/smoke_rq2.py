"""Smoke test RQ2 (unfold): the UncertainTree clearance `overlap`.
1. eval/rq1_audit/ut/a11_ut_thread.m (module: mmscore.state.compute, attribution) writes D_e and the score;
   D_lo, D_hi, centre, half-width, r_e, rho_e, B, a_e(s) and shares must equal the records
   results/rq2_unfold/data/ut/unfold_module.json and score.json as text.
2. eval/rq2_unfold/ut/a11_oracle.py (the independent oracle tools/oracle_cz3.py) on that output: the
   module and oracle columns and the relative difference must equal results/rq2_unfold/data/ut/unfold.csv.
"""
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from smoke_common import ROOT, compare_rows, matlab, out_dir, py, report, rows  # noqa: E402


def main():
    t0 = time.time()
    o = out_dir('rq2_unfold')
    inp = os.path.join(ROOT, 'results', 'rq1_audit', 'data', 'ut', 'audit_input.json')
    matlab("addpath(fullfile(causa_root(),'eval','rq1_audit','ut')); a11_ut_thread('%s', '%s');" % (o, inp))
    rec = os.path.join(ROOT, 'results', 'rq2_unfold', 'data', 'ut')
    d = []
    for name, keys in (('unfold_module.json', ['element', 'D_status', 'D_lo', 'D_hi', 'centre', 'half_width']),
                       ('score.json', ['element', 'r_e', 'B_status', 'reasons', 'a_lambda', 'sum_a', 'sources', 'B_lo', 'B_hi', 'rho_e'])):
        a, b = json.load(open(os.path.join(o, name))), json.load(open(os.path.join(rec, name)))
        for k in keys:
            if a.get(k) != b.get(k):
                d.append('%s %s: rerun %r, record %r' % (name, k, a.get(k), b.get(k)))
    py('eval/rq2_unfold/ut/a11_oracle.py', o)
    d += compare_rows(rows(os.path.join(o, 'unfold.csv')), rows(os.path.join(rec, 'unfold.csv')), ['quantity'],
                      ['module', 'oracle', 'rel_diff'], 'unfold.csv')
    return report('smoke_rq2', t0, d, 'D_e, score, oracle: 16 fields + 4 rows x 3')


if __name__ == '__main__':
    sys.exit(0 if main()[0] else 1)
