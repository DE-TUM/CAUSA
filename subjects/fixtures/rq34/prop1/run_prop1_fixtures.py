"""Run the prop1.py unit fixtures (P_prop1.json) against their hand-derived expectations."""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..'))
import prop1  # noqa: E402

bad = 0
for c in json.load(open(os.path.join(HERE, 'P_prop1.json')))['cases']:
    for r in c['revisions']:
        got = len(prop1.check_revision(c['sys'], r['k']))
        bad += got != r['fail']
        print('%-40s revision %-26s fail %d expected %d %s' % (c['id'], json.dumps(r['k']), got, r['fail'], 'OK' if got == r['fail'] else 'MISMATCH'))
    for b in c['box']:
        got = len(prop1.check_box(c['sys'], b['k_min']))
        bad += got != b['fail']
        print('%-40s box      %-26s fail %d expected %d %s' % (c['id'], json.dumps(b['k_min']), got, b['fail'], 'OK' if got == b['fail'] else 'MISMATCH'))
print('mismatches:', bad)
sys.exit(1 if bad else 0)
