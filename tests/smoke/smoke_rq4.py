"""Smoke test RQ4 (adjust).
1. The joint revision program (Eq. 8; approach/adjust/p3_plan.py, exact certification), remainderMode set
   explicitly to 'fixed' (the mode of the A5 records): on the recorded UncertainTree info
   (results/rq4_adjust/data/a5/ut/ut_ov_info.jsonl) the status, candidate, revision k, certified r_hat,
   sum k and its dual upper bound, gap, LP count and Proposition-1 verdict of CAUSA-joint and the
   coefficient-joint ablation must equal the record results/rq4_adjust/data/a5/ut/ut_ov_plan.json.
2. eval/rq4_adjust/ut_landscape/a11_landscape.py: the 101 x 101 grid, the boundaries and the
   least-tightening points must equal results/rq4_adjust/data/ut/landscape_*.csv as text.
"""
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from smoke_common import ROOT, compare_rows, out_dir, py, report, rows  # noqa: E402

REMAINDER_MODE = 'fixed'


def main():
    t0 = time.time()
    o = out_dir('rq4_adjust')
    a5 = os.path.join(ROOT, 'results', 'rq4_adjust', 'data', 'a5', 'ut')
    plan = os.path.join(o, 'ut_ov_plan.json')
    py('approach/adjust/p3_plan.py', os.path.join(a5, 'ut_ov_info.jsonl'), plan,
       os.path.join(ROOT, 'eval', 'common', 'harness', 'tasks_original', 'ut_ov.json'), REMAINDER_MODE)
    new = {t['id']: t for t in json.load(open(plan))['tasks']}
    old = {t['id']: t for t in json.load(open(os.path.join(a5, 'ut_ov_plan.json')))['tasks']}
    d = []
    if set(new) != set(old):
        d.append('plan task sets differ')
    n = 0
    for tid in sorted(set(new) & set(old)):
        for arm in ('causa_joint', 'coef_joint'):
            a, b = new[tid].get(arm) or {}, old[tid].get(arm) or {}
            for k in ('status', 'candidate', 'k', 'rhat_cert', 'sum_k', 'sum_k_upper_bound', 'gap', 'lps', 'prop1_ii'):
                n += 1
                if a.get(k) != b.get(k):
                    d.append('%s %s %s: rerun %r, record %r' % (tid, arm, k, a.get(k), b.get(k)))
    fig = os.path.join(o, 'figdata')
    py('eval/rq4_adjust/ut_landscape/a11_landscape.py', o, fig)
    rec = os.path.join(ROOT, 'results', 'rq4_adjust', 'data', 'ut')
    d += compare_rows(rows(os.path.join(o, 'landscape_grid.csv')), rows(os.path.join(rec, 'landscape_grid.csv')), ['i', 'j'],
                      ['k_caliper', 'k_disc', 'r_hat', 'r_hat_lp', 'closed_form', 'equal'], 'grid')
    d += compare_rows(rows(os.path.join(o, 'landscape_boundaries.csv')), rows(os.path.join(rec, 'landscape_boundaries.csv')),
                      ['rule', 'k_caliper_exact'], ['k_disc_exact', 'k_caliper', 'k_disc'], 'boundaries')
    d += compare_rows(rows(os.path.join(o, 'landscape_points.csv')), rows(os.path.join(rec, 'landscape_points.csv')),
                      ['kind', 'rule'], ['k_caliper', 'k_disc', 'r_hat', 'total_tightening', 'certificate'], 'points')
    return report('smoke_rq4', t0, d, 'remainderMode=%s; %d plan fields; grid 10201 points; boundaries; points' % (REMAINDER_MODE, n))


if __name__ == '__main__':
    sys.exit(0 if main()[0] else 1)
