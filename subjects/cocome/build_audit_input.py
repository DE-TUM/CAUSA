"""CoCoME rule-audit input (fixture schema) for the per-rule-set audit timing (user, 2026-10-22).

The evaluated arriving bound on RT is mag_arr(1.74 ms); the value limit RT <= 13.2 ms is outside the audit's rule
language (mag, nondeg, src, and, or) and is not encoded. Converted with approach/audit/v2_to_audit.convert_scenario
(the corpus converter: RT_max, a zero-width root, becomes a fixed value; RT = D_tot / (1 - U) is a nonlinear relation).
usage: python -I subjects/cocome/build_audit_input.py   -> subjects/cocome/audit/cocome_arr.json (stamped)"""
import importlib.util
import json
import os
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))
sys.path.insert(0, os.path.join(ROOT, 'eval', 'common'))
import provenance  # noqa: E402

spec = importlib.util.spec_from_file_location('v2a', os.path.join(ROOT, 'approach', 'audit', 'v2_to_audit.py'))
v2a = importlib.util.module_from_spec(spec)
spec.loader.exec_module(v2a)

SRC = 'subjects/cocome/cocome_mms.json'
RULES = [('R-COCOME-RT', 'RT', 'mag', 1.74)]               # mag_arr(1.74 ms) on RT


def main():
    stamp = provenance.stamp_line(__file__, [SRC])
    d = json.load(open(os.path.join(ROOT, SRC), encoding='utf-8'))
    s = d[0] if isinstance(d, list) else d
    arch = {'provenance': stamp, **v2a.convert_scenario(s, RULES, 'arr', 'cocome_arr', SRC)}
    out = os.path.join(ROOT, 'subjects', 'cocome', 'audit')
    os.makedirs(out, exist_ok=True)
    with open(os.path.join(out, 'cocome_arr.json'), 'w', newline='\n') as f:
        json.dump(arch, f, indent=1)
    print('rules:', [r['id'] for r in arch['rules']], 'relations:', [(r['target'], r['form']) for r in arch['relations'] if r['kind'] == 'physical'])


if __name__ == '__main__':
    sys.exit(main())
