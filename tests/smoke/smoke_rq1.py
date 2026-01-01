"""Smoke test RQ1 (audit): the UncertainTree four-rule audit at `overlap` (UT-A-mag2, mag4, mag10, nondeg).
1. eval/rq1_audit/ut/a11_audit_input.py regenerates the audit input; every field must equal the recorded input
   results/rq1_audit/data/ut/audit_four_input.json, and source_file must name the same scenario (its path is
   subjects/uncertaintree/... here, data/external/uncertaintree/... in the source repository).
2. eval/rq1_audit/ut/a11_audit.m audits it (MATLAB ra_audit, exact certificates); every rule's status,
   decision, minimal unsatisfiable subsets, equivalence class, near-boundary flag, DNF sizes, LP count and
   undecided subsets must equal results/rq1_audit/data/ut/audit_four.csv (run label and runtime excluded).
"""
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from smoke_common import ROOT, compare_rows, matlab, out_dir, py, report, rows  # noqa: E402
sys.path.insert(0, os.path.join(ROOT, 'eval', 'common'))
import causa_root  # noqa: E402


def main():
    t0 = time.time()
    o = out_dir('rq1_audit')
    inp = os.path.join(o, 'audit_four_input.json')
    py('eval/rq1_audit/ut/a11_audit_input.py', inp, 'UT-A-mag0')
    rec = os.path.join(ROOT, 'results', 'rq1_audit', 'data', 'ut')
    d = []
    a, b = json.load(open(inp, encoding='utf-8')), json.load(open(os.path.join(rec, 'audit_four_input.json'), encoding='utf-8'))
    # source_file names the scenario's path: subjects/uncertaintree/... here, data/external/uncertaintree/... in the
    # source repository; the two must name the same file, every other field must be equal
    if os.path.normcase(causa_root.subject(b['source_file'])) != os.path.normcase(os.path.join(ROOT, *a['source_file'].split('/'))):
        d.append('source_file %r does not map to %r' % (b['source_file'], a['source_file']))
    for k in sorted(set(a) | set(b)):
        if k != 'source_file' and a.get(k) != b.get(k):
            d.append('audit input field %s differs from the record' % k)
    matlab("addpath(fullfile(causa_root(),'eval','rq1_audit','ut')); a11_audit('%s', '%s', 'audit_four');" % (o, inp))
    F = ['status', 'reasons', 'decision', 'group_contradiction', 'minimal_unsat_subsets', 'equivalence_class', 'near_boundary',
         'dnf_size_all_rules', 'dnf_size_max_query', 'n_lp', 'undecided_subsets', 'flags']
    d += compare_rows(rows(os.path.join(o, 'audit_four.csv')), rows(os.path.join(rec, 'audit_four.csv')), ['rule_id'], F, 'audit_four')
    return report('smoke_rq1', t0, d, 'audit input fields; 4 rules x %d fields' % len(F))


if __name__ == '__main__':
    sys.exit(0 if main()[0] else 1)
