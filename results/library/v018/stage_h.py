"""A (table counts), F summary and H (lib_numbers.tex) for the full run on the LibraryCorpus systems (commit 3e5ed1fa).
usage: python -B stage_h.py <export dir>"""
import csv
import json
import os
import sys
from collections import Counter
from fractions import Fraction as Fr
from statistics import median

import duckdb

D = sys.argv[1].replace('\\', '/')
OUT = os.path.dirname(os.path.abspath(__file__))
COMMIT = '3e5ed1facaca955ea3a71e1395ebfc459c6ea866'
LIB = {'MSL': 'msl', 'Buildings': 'buildings', 'AixLib': 'aixlib', 'IDEAS': 'ideas'}
rd = lambda p: list(csv.DictReader(l for l in open(os.path.join(OUT, p), encoding='utf-8') if not l.startswith('#')))  # noqa: E731
sel = [l.strip().split(',')[:2] for l in open(os.path.join(OUT, 'selected.csv')) if not l.startswith(('#', 'library'))]
Q = json.load(open(os.path.join(OUT, 'quantities.json'), encoding='utf-8'))['quantities']
SV = json.load(open(os.path.join(OUT, 'stage_values.json'), encoding='utf-8'))
V, frow = SV['V'], SV['frow']
score, revs, adj = rd('run_full_score.csv'), rd('run_full_revisions.csv'), rd('run_full_adjust.csv')
audit = rd('run_full_requirements_audit.csv')
src = rd('sources_intervals.csv')

# ---------------- A: table counts
con = duckdb.connect()
con.execute("create table s(library varchar, system_key varchar)")
con.executemany("insert into s values (?,?)", sel)
cnt = Counter()
for L, d in LIB.items():
    j = f"join s on s.library='{L}' and s.system_key=x.system_key"
    cnt['models'] += con.execute(f"select count(*) from '{D}/{d}/models.parquet' x {j}").fetchone()[0]
    cnt['params'] += con.execute(f"select count(*) from '{D}/{d}/params.parquet' x {j}").fetchone()[0]
    cnt['sys_params'] += con.execute(f"""select count(*) from '{D}/{d}/roots.parquet' x {j} where x.owner_kind in ('system', 'record')
        and not exists (select 1 from '{D}/{d}/params.parquet' p where p.system_key=x.system_key and p.model_id=coalesce(x.owner, '') and p.name=x.name)""").fetchone()[0]
    cnt['physical_relations'] += con.execute(f"select count(*) from '{D}/{d}/derived.parquet' x {j}").fetchone()[0]
    cnt['connections'] += con.execute(f"select count(*) from '{D}/{d}/relations.parquet' x {j}").fetchone()[0]
nz = sum(1 for r in src if float(r['upper']) > float(r['lower']))
A = dict(systems=len(sel), models=cnt['models'], elements=cnt['params'] + cnt['sys_params'], physical_relations=cnt['physical_relations'],
         connections=cnt['connections'], sources_nonzero=nz, sources=len(src), traced_quantities=len(Q), scoped=len(score),
         rules=len(score), rule_types=len({r['rule'] for r in score}), rule_systems=len({(r['library'], r['system_key']) for r in score}))
open(os.path.join(OUT, 'run_full_A_counts.txt'), 'w', encoding='utf-8').write('\n'.join('%s: %s' % kv for kv in A.items()) + '\n')

# ---------------- F summary
def fsum(rows):
    ok = [r for r in rows if r['shaped'] == 'realizable' and r['ord_ok']]
    rat = [float(Fr(r['ts']) / Fr(r['to'])) for r in ok if Fr(r['to']) > 0]
    return dict(n=len(rows), shaped_realizable=sum(r['shaped'] == 'realizable' for r in rows), ordered_ok=sum(r['ord_ok'] for r in rows),
                picked=dict(Counter(r['pick'] for r in rows)), confirmed=sum(r['pick'] != 'none' for r in rows),
                ratio_median=median(rat) if rat else None, ratio_max=max(rat) if rat else None, ratio_min=min(rat) if rat else None)


Fall = fsum(frow)
Fmix = {g: fsum([r for r in frow if r['mix'] == g]) for g in ('single-source', 'multi-source')}
Ftier = {g: fsum([r for r in frow if r['tier'] == g]) for g in ('all default', 'all standard', 'mixed')}

# ---------------- counts per class
viol = [r for r in score if r['status'] == 'violated']
cls = Counter((r['tier_class'], r['verdict']) for r in revs)
cross = sum(x == 'other' for r in audit for x in r['reach'].split(';'))
cross_total = sum(len(r['reach'].split(';')) for r in audit)
conf = sum(r['counterfactual'].startswith('confirmed') for r in revs)
nl_viol = sum(r['class'] == 'nonlinear' for r in viol)
DM = V['D']['multi-source']

M = [
    ('libSys', A['systems'], 'library systems selected (endpoints resolved, >= 2 shared roots with >= 2 consumers and an interval; copies counted once)'),
    ('libSrc', A['sources'], 'uncertainty sources = shared roots with an interval (all with nonzero width: %d)' % nz),
    ('libQ', A['traced_quantities'], 'traced derived quantities (depend on >= 1 source)'),
    ('libRules', A['rules'], 'scoped quantities with a bound rule (rule instances; %d rule types, rules.csv)' % A['rule_types']),
    ('libRuleSys', A['rule_systems'], 'systems with >= 1 rule'),
    ('libViol', len(viol), 'violated rules (margin < 0, beyond 1e-9 of the bound)'),
    ('libViolMulti', sum(r['source_mix'] == 'multi-source' for r in viol), 'violated rules on multi-source quantities'),
    ('libNL', nl_viol, 'violated rules on nonlinear quantities'),
    ('libConf', conf, 'nonlinear revisions (group Eq. 8) confirmed by renewed taylorRemainder propagation (of %d)' % sum(r['class'] == 'nonlinear' and r['verdict'] == 'realizable' for r in revs)),
    ('libBest', DM['best'], 'violated multi-source quantities where removing the largest contribution is the most effective single removal (of \\libMV)'),
    ('libMV', DM['n'], 'violated multi-source quantities evaluated by single-source removal (denominator of \\libBest)'),
    ('libUnreal', sum(r['verdict'] == 'unrealizable' for r in revs), 'violated rules in unrealizable groups (exact certificate at k = k_min)'),
    ('libExcess', '%.2f' % DM['median_share'], 'median share of the excess removed by removing the largest contribution (multi-source, capped at 1)'),
    ('libUniform', '%.2f' % DM['median_uniform'], 'median exact expected share of the excess removed by a uniform choice of one upstream source (multi-source)'),
    ('libSampled', V['sampled'], 'nonlinear quantities sampled (20 000 random points + all corners each); samples outside the enclosure: %d' % V['outside']),
    ('libTight', V['tight'], 'nonlinear quantities whose enclosure coincides with the sampled range (relative 1e-6)'),
    ('libWider', V['wider'], 'nonlinear quantities whose enclosure is wider than the sampled range (ratio %.3f to %.3f, median %.3f)' % (V['ratio_min'], V['wider_ratio_max'], V['wider_ratio_median'])),
    ('libCross', cross, 'source-quantity pairs crossing into another component'),
    ('libCrossTotal', cross_total, 'source-quantity pairs of scoped quantities'),
]
for tc, nm in (('all standard', 'Std'), ('mixed', 'Mixed'), ('all default', 'Def')):
    for vd, vn in (('realizable', 'Real'), ('unrealizable', 'Unreal'), ('undecided', 'Undec')):
        M.append(('lib%s%s' % (vn, nm), cls[(tc, vd)], 'violated rules, %s sources, %s' % (tc, vd)))
with open(os.path.join(OUT, 'lib_numbers.tex'), 'w', encoding='utf-8') as f:
    f.write('%% LibraryCorpus library evaluation, commit %s; rules.csv / kmin.csv as in frozen.sha256\n' % COMMIT)
    for name, val, desc in M:
        f.write('\\newcommand{\\%s}{%s}%% %s\n' % (name, val, desc))
print('A:', A)
print('F all:', Fall); print('F by mix:', Fmix); print('F by tier:', Ftier)
print('class counts:', dict(cls))
print('groups:', Counter(r['verdict'] for r in adj), 'with >1 rule:', sum(int(r['violated_quantities']) > 1 for r in adj), 'of', len(adj))
json.dump(dict(A=A, F=Fall, Fmix=Fmix, Ftier=Ftier), open(os.path.join(OUT, 'run_full_AF.json'), 'w', encoding='utf-8'), indent=1)
