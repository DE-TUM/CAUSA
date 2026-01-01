"""Step 1b: the source table of the selected systems -> sources_intervals.csv (here). A source is a PHYSICAL root
with >= 2 consumers and an interval in `uncertainty` (3e5ed1fa lists non-physical roots too; they never carry an
interval and are excluded explicitly). Same query as the ee7ed650 run (ad hoc there), saved as a script.
usage: python -B build_sources.py <export dir>"""
import os
import sys

import duckdb

D = sys.argv[1].replace('\\', '/')
OUT = os.path.dirname(os.path.abspath(__file__))
con = duckdb.connect()
sel = [l.strip().split(',')[:2] for l in open(os.path.join(OUT, 'selected.csv'), encoding='utf-8') if not l.startswith(('#', 'library'))]
lib = {'MSL': 'msl', 'Buildings': 'buildings', 'AixLib': 'aixlib', 'IDEAS': 'ideas'}
con.execute("create table s(library varchar, system_key varchar)")
con.executemany("insert into s values (?,?)", sel)
parts = []
for L, d in lib.items():
    parts.append(f"""select '{L}' library, r.system_key, r.owner, r.owner_kind, r.name, r.consumers, r.tier rtier, r.rule rrule,
        u.elem_index, u.kind, u.tier, u.rule, u.rule_basis, u.reference, u.rel_tol, u.lower, u.upper, u.value
      from '{D}/{d}/roots.parquet' r join s on s.library='{L}' and s.system_key=r.system_key
      join '{D}/{d}/uncertainty.parquet' u on u.system_key=r.system_key and u.owner=r.owner and u.owner_kind=r.owner_kind and u.name=r.name
      where r.physical and r.consumers>=2 and u.lower is not null and u.upper is not null""")
con.execute("create table src as " + " union all ".join(parts))
con.execute(f"copy (select * from src order by library, system_key, owner, name) to '{OUT}/sources_intervals.csv' (header, delimiter ',')")
print('sources:', con.execute("select count(*) from src").fetchone()[0])
