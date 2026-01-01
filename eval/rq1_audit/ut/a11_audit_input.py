"""A11 step 1: rule-audit input for the UncertainTree violating configuration (format conversion only).

usage: python a11_audit_input.py <out.json> [rule id to drop ...]
Scenario: data/external/uncertaintree/utree_cps4DiscreteAndContinousUncertaintyTest_mms.json, converted
by audit/tools/v2_to_audit.py:convert_scenario. Rules declared at the clearance element `overlap`, each
a separate rule, arriving reading:
  UT-A-mag2    mag_arr(2 mm)
  UT-A-mag4    mag_arr(4 mm)
  UT-A-mag10   mag_arr(10 mm)
  UT-A-nondeg  nondeg_arr
  UT-A-mag0    mag_arr(0)
The converter writes mag atoms; the nondeg atom is added in the same schema ({"op": "nondeg", "k": "arr"},
as the converter writes it inside the compound kind). Rule ids given after OUT are left out (the second
audit run drops UT-A-mag0). Nothing is evaluated here: MATLAB ra_audit decides.
"""
import json
import os
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..'))
sys.path.insert(0, os.path.join(ROOT, 'approach', 'audit'))
from v2_to_audit import convert_scenario  # noqa: E402

FILE = 'subjects/uncertaintree/utree_cps4DiscreteAndContinousUncertaintyTest_mms.json'
ELEMENT = 'overlap'
MAG = [('UT-A-mag2', 2.0), ('UT-A-mag4', 4.0), ('UT-A-mag10', 10.0)]


def main(out, *drop):
    raw = json.load(open(os.path.join(ROOT, FILE), encoding='utf-8'))
    raw = raw if isinstance(raw, list) else [raw]
    assert len(raw) == 1, len(raw)
    spec = [(rid, ELEMENT, 'mag', eps) for rid, eps in MAG]
    arch = convert_scenario(raw[0], spec, 'arr', 'a11_utree_cps4', FILE)
    arch['rules'].append({'id': 'UT-A-nondeg', 'element': ELEMENT, 'phi': {'op': 'nondeg', 'k': 'arr'}})
    arch['rules'].append({'id': 'UT-A-mag0', 'element': ELEMENT, 'phi': {'op': 'mag', 'k': 'arr', 'eps': 0.0}})
    assert set(drop) <= {r['id'] for r in arch['rules']}, drop
    arch['rules'] = [r for r in arch['rules'] if r['id'] not in drop]
    with open(out, 'w', encoding='utf-8', newline='\n') as f:
        json.dump(arch, f, ensure_ascii=False, indent=1)
    print('rules:', [r['id'] for r in arch['rules']])


if __name__ == '__main__':
    main(*sys.argv[1:])
