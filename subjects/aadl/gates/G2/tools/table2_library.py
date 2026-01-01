"""Table II, Modelica libraries row, under the one rule (user, 2026-10-22), from the LibraryCorpus export 3e5ed1fa and the
v018 selection (82 systems). Each system is its own subject (one scenario), so identities are per system:
  model     (system, model_id)
  element   (system, owner, name, value)      params + system/record roots without a param row (stage_h.py), name + value
  relation  (system, owner, name, expression) derived quantities = one equation each (stage_h 'physical_relations')
  source    distinct roots with nonzero width (sources_intervals.csv: upper > lower), (system, owner, name, lower, upper)
Scoped elements and rules: the ones the evaluation evaluates (run_full_score.csv rows). Read only.
usage: python -I table2_library.py <export dir> <v018 dir>"""
import csv
import os
import sys

import duckdb

E, V = sys.argv[1].replace('\\', '/'), sys.argv[2]
LIB = {'MSL': 'msl', 'Buildings': 'buildings', 'AixLib': 'aixlib', 'IDEAS': 'ideas'}
sel = [l.strip().split(',')[:2] for l in open(os.path.join(V, 'selected.csv')) if not l.startswith(('#', 'library'))]
con = duckdb.connect()
con.execute("create table s(library varchar, system_key varchar)")
con.executemany("insert into s values (?,?)", sel)
tot = dict(models=0, models_rows=0, elements=0, elements_rows=0, relations=0, relations_rows=0)
for L, d in LIB.items():
    j = f"join s on s.library='{L}' and s.system_key=x.system_key"
    q = lambda sql: con.execute(sql).fetchone()[0]  # noqa: E731
    tot['models_rows'] += q(f"select count(*) from '{E}/{d}/models.parquet' x {j}")
    tot['models'] += q(f"select count(distinct (x.system_key, x.model_id)) from '{E}/{d}/models.parquet' x {j}")
    el = f"""select x.system_key, x.model_id as owner, x.name, coalesce(cast(x.value as varchar), x.value_raw) as v
               from '{E}/{d}/params.parquet' x {j}
             union all
             select x.system_key, coalesce(x.owner, ''), x.name, cast(x.value as varchar)
               from '{E}/{d}/roots.parquet' x {j} where x.owner_kind in ('system', 'record')
                and not exists (select 1 from '{E}/{d}/params.parquet' p where p.system_key=x.system_key
                                and p.model_id=coalesce(x.owner, '') and p.name=x.name)"""
    tot['elements_rows'] += q(f"select count(*) from ({el})")
    tot['elements'] += q(f"select count(*) from (select distinct * from ({el}))")
    tot['relations_rows'] += q(f"select count(*) from '{E}/{d}/derived.parquet' x {j}")
    tot['relations'] += q(f"select count(distinct (x.system_key, coalesce(x.owner, ''), x.name, x.expression)) from '{E}/{d}/derived.parquet' x {j}")
src = list(csv.DictReader(l for l in open(os.path.join(V, 'sources_intervals.csv'), encoding='utf-8') if not l.startswith('#')))
srcs = {(r['library'], r['system_key'], r['owner'], r['name'], r['lower'], r['upper']) for r in src if float(r['upper']) > float(r['lower'])}
score = list(csv.DictReader(l for l in open(os.path.join(V, 'run_full_score.csv'), encoding='utf-8') if not l.startswith('#')))
print('systems', len(sel))
print('models %d (rows %d)' % (tot['models'], tot['models_rows']))
print('elements %d (rows %d)' % (tot['elements'], tot['elements_rows']))
print('relations %d (rows %d)' % (tot['relations'], tot['relations_rows']))
print('sources %d (rows %d)' % (len(srcs), len(src)))
print('scoped/rules evaluated %d rows; distinct scoped quantities %d; columns %s' % (
    len(score), len({(r['library'], r['system_key'], r.get('quantity', r.get('element', ''))) for r in score}), list(score[0].keys())[:8]))
