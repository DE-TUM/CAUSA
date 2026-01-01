"""My corpus reading (corpus_check.from_scenario) on the converter fixtures C1-C3
(audit/tools/converter_fixtures, rule-audit 30cbbe0): the expected converted
elements and relations must be reproduced. The converter itself is not read."""
import glob
import json
import os
from fractions import Fraction

from corpus_check import from_scenario

HERE = os.path.dirname(os.path.abspath(__file__))


def main():
    ok_all = True
    for p in sorted(glob.glob(os.path.join(HERE, '..', 'tools', 'converter_fixtures', '*.json'))):
        d = json.load(open(p, encoding='utf-8'), parse_float=Fraction, parse_int=Fraction)
        sc = d['corpus'][0] if isinstance(d['corpus'], list) else d['corpus']
        got = from_scenario(sc)
        exp = d['expected']
        diffs = []
        ge = {e['name']: e for e in got['elements']}
        for n, e in exp['elements'].items():
            g = ge.get(n)
            v = None if e['value'] is None else Fraction(e['value'])
            gv = None if g is None or g['value'] is None else Fraction(g['value'])
            if g is None or g['band'] != e['band'] or gv != v:
                diffs.append('element %s: got %s expected %s' % (n, g, e))
        gr = [r for r in got['relations'] if r['kind'] == 'physical']
        for er in exp['relations']:
            m = [r for r in gr if r['target'] == er['target']]
            if len(m) != 1:
                diffs.append('relation %s: %d found' % (er['target'], len(m)))
                continue
            r = m[0]
            if r['inputs'] != er['inputs'] or r['form'] != er['form'] or bool(r.get('issue')) != er['issue']:
                diffs.append('relation %s: got %s/%s/issue=%s expected %s'
                             % (er['target'], r['inputs'], r['form'], bool(r.get('issue')), er))
            if 'coeffs' in er and [Fraction(c) for c in r.get('coeffs', [])] != [Fraction(c) for c in er['coeffs']]:
                diffs.append('relation %s coeffs: got %s expected %s' % (er['target'], r.get('coeffs'), er['coeffs']))
        ok_all &= not diffs
        print('%s: %s' % (d['id'], 'MATCH' if not diffs else 'DIFFER'))
        for x in diffs:
            print('   ', x)
    print('ALL MATCH' if ok_all else 'SOME DIFFER')


if __name__ == '__main__':
    main()
