"""Apply rules.csv to the 901 traced quantities: bound half-width per quantity (or no rule). Writes
run_full_requirements.csv and prints the coverage. usage: python -B rules_apply.py <export dir>"""
import csv
import json
import os
import sys
from collections import Counter, defaultdict

import duckdb

D = sys.argv[1].replace('\\', '/')
OUT = os.path.dirname(os.path.abspath(__file__))
Q = json.load(open(os.path.join(OUT, 'quantities.json'), encoding='utf-8'))['quantities']
LIB = {'MSL': 'msl', 'Buildings': 'buildings', 'AixLib': 'aixlib', 'IDEAS': 'ideas'}
ISO_M = [(0.5, 3, 0.1), (3, 6, 0.1), (6, 30, 0.2), (30, 120, 0.3), (120, 400, 0.5), (400, 1000, 0.8), (1000, 2000, 1.2), (2000, 4000, 2.0)]
rules = {r['unit']: r for r in csv.DictReader(open(os.path.join(OUT, 'rules.csv'), encoding='utf-8')) if r['rule_id'] != '-'}

con = duckdb.connect()
unit = {}
for L, d in LIB.items():
    for r in con.execute(f"select system_key, owner, owner_kind, name, unit from '{D}/{d}/derived.parquet'").df().itertuples():
        unit[(L, r.system_key, r.name if r.owner_kind == 'system' or not r.owner else r.owner + '.' + r.name)] = r.unit


def bound(u, v, key=None, q=None):
    """half-width of the requirement interval around the nominal value v, or None."""
    r = rules.get(u)
    if r is None or v is None:
        return None, ''
    if r['applies_to'].startswith('supply/grid frequency only'):
        sysname, rest = r['applies_to'].split(': ', 1)[1].split(' (')[0].split(' ', 1)
        if key != sysname or q not in [s.strip() for s in rest.split(';')]:
            return None, ''
    k = r['bound_kind']
    if k == 'relative':
        return float(r['bound']) * abs(v), r['rule_id']
    if k == 'absolute by nominal size':
        mm = abs(v) * 1000
        for lo, hi, t in ISO_M:
            if lo < mm <= hi:
                return t / 1000, r['rule_id']
        return None, ''
    if k == 'absolute formula':
        return 0.3 + 0.005 * abs(v - 273.15), r['rule_id']
    raise ValueError(k)


rows = []
for x in Q:
    u = unit[(x['library'], x['system_key'], x['quantity'])]
    b, rid = bound(u, x['value'], x['system_key'], x['quantity'])
    rows.append(dict(library=x['library'], system_key=x['system_key'], quantity=x['quantity'], unit=u, value=x['value'],
                     n_sources=len(x['sources']), rule_id=rid, bound_halfwidth=b))
with open(os.path.join(OUT, 'run_full_requirements.csv'), 'w', encoding='utf-8', newline='') as f:
    f.write('# requirements = rules.csv applied to the traced quantities (LibraryCorpus 3e5ed1fa)\n')
    w = csv.DictWriter(f, list(rows[0]))
    w.writeheader(); w.writerows(rows)

cov = [r for r in rows if r['rule_id']]
say = print
say('quantities with a rule: %d of %d; systems with >=1 ruled quantity: %d of %d' % (
    len(cov), len(rows), len({(r['library'], r['system_key']) for r in cov}), len({(r['library'], r['system_key']) for r in rows})))
for grp, name in ((lambda r: r['n_sources'] == 1, 'single-source'), (lambda r: r['n_sources'] > 1, 'multi-source')):
    a = [r for r in rows if grp(r)]; c = [r for r in a if r['rule_id']]
    say('  %-13s %d of %d quantities, %d systems' % (name, len(c), len(a), len({(r['library'], r['system_key']) for r in c})))
byr = defaultdict(list)
for r in cov:
    byr[r['rule_id']].append(r)
for k in sorted(byr):
    say('  %s: %d quantities (%d multi-source) in %d systems; libraries %s' % (k, len(byr[k]), sum(r['n_sources'] > 1 for r in byr[k]),
        len({(r['library'], r['system_key']) for r in byr[k]}), dict(Counter(r['library'] for r in byr[k]))))
lm = [r for r in rows if r['unit'] == 'm' and not r['rule_id']]
say('  lengths outside ISO 2768-1 class m (0.5 mm to 4 m): %d of %d' % (len(lm), sum(r['unit'] == 'm' for r in rows)))
say('  per library: %s' % {L: '%d/%d' % (sum(1 for r in cov if r['library'] == L), sum(1 for r in rows if r['library'] == L)) for L in LIB})
