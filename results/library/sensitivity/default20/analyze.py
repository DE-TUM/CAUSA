"""Post-process mq_attr.csv into the run outputs (all in this folder; nothing to the export).
  run_a_attribution.csv  run (a): per quantity, a(s) per source, a(lambda), r, shares, top source, nonlinear flag
  run_a_systems.csv      run (a): per system summary
  run_a_std.csv          run (a), restricted to the 52 standard-informed sources (others fixed at their centre)
  run_b_sensitivity.csv  run (b), SEPARATE: synthetic bounds +-5/10/20 % of each quantity's default value
  summary.txt            the numbers for the report
LibraryCorpus commit 3e5ed1fa. usage: python -B analyze.py <export dir>"""
import csv
import json
import os
import sys
from collections import Counter, defaultdict

import duckdb

D = sys.argv[1].replace('\\', '/')
OUT = os.path.dirname(os.path.abspath(__file__))
COMMIT = '3e5ed1facaca955ea3a71e1395ebfc459c6ea866'
Q = json.load(open(os.path.join(OUT, 'quantities.json'), encoding='utf-8'))['quantities']
T = json.load(open(os.path.join(OUT, 'tasks.json'), encoding='utf-8'))
res = {}
for r in csv.DictReader(open(os.path.join(OUT, 'mq_attr.csv'), encoding='utf-8')):
    res[(int(r['id']), r['run'])] = r
src = duckdb.connect().execute(f"select * from read_csv_auto('{OUT}/sources_intervals.csv')").df()
nsrc = defaultdict(int)
for r in src.itertuples():
    nsrc[(r.library, r.system_key)] += 1
L = []


def say(s=''):
    L.append(s); print(s)


def parse(r):
    coef = [abs(float(v)) for v in r['coef'].split(';')] if r['coef'] else []
    lo, hi = float(r['rem_lo']), float(r['rem_hi'])
    return coef, (hi - lo) / 2, float(r['g_c'])


def stamp(f):
    f.write('# LibraryCorpus commit %s; CAUSA mmscore.state.taylorRemainder (CORA taylm order 1, bnb, tau 1e-12)\n' % COMMIT)


rows, bad = [], []
for t, x in zip(T, Q):
    r = res.get((t['id'], 'full'))
    if r is None or r['status'] != 'ok':
        bad.append((x['library'], x['system_key'], x['quantity'], r['status'] if r else 'missing')); continue
    a, lam, gc = parse(r)
    rr = sum(a) + lam
    order = sorted(range(len(a)), key=lambda j: -a[j])
    top = t['sources'][order[0]] if rr > 0 and a and a[order[0]] > 0 else ''
    rows.append(dict(x=x, t=t, a=a, lam=lam, r=rr, gc=gc, top=top, share_top=(a[order[0]] / rr) if rr > 0 and a else 0,
                     share_lam=lam / rr if rr > 0 else 0))

with open(os.path.join(OUT, 'run_a_attribution.csv'), 'w', encoding='utf-8', newline='') as f:
    stamp(f)
    w = csv.writer(f)
    w.writerow(['library', 'system_key', 'quantity', 'class', 'nonlinear_flag', 'value_export', 'centre_value', 'r',
                'a_lambda', 'share_lambda', 'top_source', 'share_top', 'sources', 'a_s', 'tiers', 'rules', 'flags'])
    for z in rows:
        x, t = z['x'], z['t']
        w.writerow([x['library'], x['system_key'], x['quantity'], 'linear' if x['linear'] else 'nonlinear',
                    '' if x['linear'] else 'NONLINEAR', x['value'], '%.12g' % z['gc'], '%.12g' % z['r'], '%.12g' % z['lam'],
                    '%.6f' % z['share_lam'], z['top'], '%.6f' % z['share_top'], ';'.join(t['sources']),
                    ';'.join('%.12g' % v for v in z['a']), ';'.join(t['tier']), ';'.join(t['rule']), ';'.join(x.get('flags', []))])

say('LibraryCorpus commit %s' % COMMIT)
say('run (a): %d quantities attributed, %d failed in the remainder computation' % (len(rows), len(bad)))
for b in bad[:10]:
    say('  failed: %s' % (b,))
lin = [z for z in rows if z['x']['linear']]; nl = [z for z in rows if not z['x']['linear']]
say('  linear %d, nonlinear %d (flagged NONLINEAR; a(lambda) = half-width of the order-1 taylm remainder)' % (len(lin), len(nl)))
say('  nonlinear: a(lambda) share of r: median %.2e, max %.2e' % (sorted(z['share_lam'] for z in nl)[len(nl) // 2] if nl else 0,
                                                                  max((z['share_lam'] for z in nl), default=0)))
# centre value vs exported value
mism = [z for z in rows if z['x']['value'] is not None and abs(z['gc'] - z['x']['value']) > 1e-6 * max(1, abs(z['x']['value']))]
say('  centre value differs from the exported value (rel 1e-6) for %d of %d quantities with a value' % (
    len(mism), sum(z['x']['value'] is not None for z in rows)))

# per system
by = defaultdict(list)
for z in rows:
    by[(z['x']['library'], z['x']['system_key'])].append(z)
with open(os.path.join(OUT, 'run_a_systems.csv'), 'w', encoding='utf-8', newline='') as f:
    stamp(f)
    w = csv.writer(f)
    w.writerow(['library', 'system_key', 'sources', 'sources_reaching', 'quantities', 'nonlinear', 'traced_paths',
                'single_source_quantities', 'median_share_top', 'distinct_top_sources'])
    for (lib, key), zs in sorted(by.items()):
        reach = {s for z in zs for s in z['t']['sources']}
        paths = sum(len(z['t']['sources']) for z in zs)
        st = sorted(z['share_top'] for z in zs)
        w.writerow([lib, key, nsrc[(lib, key)], len(reach), len(zs), sum(not z['x']['linear'] for z in zs), paths,
                    sum(len(z['t']['sources']) == 1 for z in zs), '%.4f' % st[len(st) // 2], len({z['top'] for z in zs})])
paths = sum(len(z['t']['sources']) for z in rows)
reach = {(z['x']['library'], z['x']['system_key'], s) for z in rows for s in z['t']['sources']}
say('summary: %d systems, %d sources (%d reach >=1 quantity), %d quantities, %d traced source->quantity paths' % (
    len(by), len(src), len(reach), len(rows), paths))
k = Counter(len(z['t']['sources']) for z in rows)
say('  sources per quantity: %s' % dict(sorted(k.items())))
multi = [z for z in rows if len(z['t']['sources']) > 1]
bins = Counter(min(int(z['share_top'] * 10), 9) for z in multi)
say('  multi-source quantities: %d; top-source share distribution (deciles): %s' % (
    len(multi), {'%d-%d%%' % (10 * b, 10 * b + 10): bins[b] for b in sorted(bins)}))
tiers = Counter()
for z in rows:
    for j, s in enumerate(z['t']['sources']):
        tiers[z['t']['tier'][j]] += z['a'][j] / z['r'] if z['r'] > 0 else 0
tot = sum(tiers.values()) or 1
say('  attribution mass by interval tier: %s' % {k: '%.1f%%' % (100 * v / tot) for k, v in tiers.items()})

# restricted to the 52 standard-informed sources
cmp_rows, same, n = [], 0, 0
for z in rows:
    t = z['t']
    if not t['any_std']:
        continue
    r = res.get((t['id'], 'std'))
    if r is None or r['status'] != 'ok':
        continue
    a, lam, _ = parse(r)
    rr = sum(a) + lam
    order = sorted(range(len(a)), key=lambda j: -a[j])
    top = t['sources'][order[0]] if rr > 0 and a[order[0]] > 0 else ''
    n += 1; same += top == z['top']
    cmp_rows.append([z['x']['library'], z['x']['system_key'], z['x']['quantity'], z['top'], top, top == z['top'], '%.12g' % rr, '%.12g' % z['r']])
with open(os.path.join(OUT, 'run_a_std.csv'), 'w', encoding='utf-8', newline='') as f:
    stamp(f)
    w = csv.writer(f)
    w.writerow(['library', 'system_key', 'quantity', 'top_full', 'top_std_only', 'same', 'r_std_only', 'r_full'])
    w.writerows(cmp_rows)
say('run (a) restricted to the 52 standard-informed sources: %d systems, %d quantities; top source same as full run: %d of %d' % (
    len({(c[0], c[1]) for c in cmp_rows}), n, same, n))

# run (b), separate
with open(os.path.join(OUT, 'run_b_sensitivity.csv'), 'w', encoding='utf-8', newline='') as f:
    stamp(f)
    f.write('# RUN (b), SYNTHETIC BOUNDS: +-p of each quantity\'s exported default value; not part of run (a)\n')
    w = csv.writer(f)
    w.writerow(['library', 'system_key', 'quantity', 'value', 'r', 'status_5', 'status_10', 'status_20', 'margin_5', 'margin_10', 'margin_20', 'top_source'])
    viol = Counter(); tie = Counter(); usable = 0
    for z in rows:
        v = z['x']['value']
        if v is None or v == 0:
            continue
        usable += 1
        m = {p: p / 100 * abs(v) - z['r'] for p in (5, 10, 20)}
        stt = {}
        for p in m:                                   # at the bound: |margin| <= 1e-9 of the bound (float ties)
            stt[p] = 'at_bound' if abs(m[p]) <= 1e-9 * p / 100 * abs(v) else ('violated' if m[p] < 0 else 'within')
            viol[p] += stt[p] == 'violated'; tie[p] += stt[p] == 'at_bound'
        w.writerow([z['x']['library'], z['x']['system_key'], z['x']['quantity'], v, '%.12g' % z['r']] +
                   [stt[p] for p in (5, 10, 20)] + ['%.12g' % m[p] for p in (5, 10, 20)] + [z['top']])
say('RUN (b), synthetic bounds (separate): %d quantities with a nonzero default value' % usable)
for p in (5, 10, 20):
    say('  +-%d%%: violated margin in %d of %d; exactly at the bound (within 1e-9) %d' % (p, viol[p], usable, tie[p]))
say('  top-ranked source per quantity across the three levels: identical in %d of %d (the bound does not enter a(s))' % (usable, usable))
open(os.path.join(OUT, 'summary.txt'), 'w', encoding='utf-8').write('\n'.join(L) + '\n')
