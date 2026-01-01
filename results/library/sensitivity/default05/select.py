"""Step 1, selection over the LibraryCorpus ICSA export (commit 3e5ed1fa, read-only). Writes selected.csv and
selection.sql next to this script. usage: python -B select.py <export dir>"""
import os
import sys

import duckdb

D = sys.argv[1].replace('\\', '/')
OUT = os.path.dirname(os.path.abspath(__file__))
LIBS = [('msl', 'MSL', 1), ('buildings', 'Buildings', 2), ('aixlib', 'AixLib', 3), ('ideas', 'IDEAS', 4)]

per_lib = []
for d, name, pref in LIBS:
    per_lib.append(f"""
  select '{name}' as library, {pref} as pref, c.system_key
  from '{D}/{d}/catalog.parquet' c
  where c.endpoints_unresolved = 0                                   -- every endpoint resolved
    and (select count(*) from '{D}/{d}/roots.parquet' r              -- >= 2 shared roots ...
         where r.system_key = c.system_key and r.physical                  -- 3e5ed1fa: physical roots only (criteria as before)
           and r.consumers >= 2                                      -- ... each with >= 2 consumers
           and exists (select 1 from '{D}/{d}/uncertainty.parquet' u -- ... and an interval
                       where u.system_key = r.system_key and u.owner = r.owner
                         and u.owner_kind = r.owner_kind and u.name = r.name
                         and u.lower is not null and u.upper is not null)) >= 2""")
SELECTION = 'create table selected as' + '\n  union all'.join(per_lib) + ';'

con = duckdb.connect()
con.execute(SELECTION)
before = dict(con.execute("select library, count(*) from selected group by 1").fetchall())

# copy clusters: connected components of is_copy links (over all systems), one representative per cluster
links = con.execute(f"select system_a, library_a, system_b, library_b from '{D}/cross_library_links.parquet' where is_copy").fetchall()
parent = {}


def find(x):
    parent.setdefault(x, x)
    while parent[x] != x:
        parent[x] = parent[parent[x]]
        x = parent[x]
    return x


for a, la, b, lb in links:
    ra, rb = find((la, a)), find((lb, b))
    if ra != rb:
        parent[ra] = rb
sel = con.execute("select library, pref, system_key from selected").fetchall()
groups = {}
for lib, pref, key in sel:
    groups.setdefault(find((lib, key)), []).append((pref, lib, key))
keep, dropped = [], []
for g in groups.values():
    g.sort()
    keep.append(g[0])
    dropped += [(x, g[0]) for x in g[1:]]
after = {}
for _, lib, _ in keep:
    after[lib] = after.get(lib, 0) + 1
clusters_multi = sum(1 for g in groups.values() if len(g) > 1)

with open(os.path.join(OUT, 'selection.sql'), 'w', encoding='utf-8') as f:
    f.write(SELECTION + '\n')
with open(os.path.join(OUT, 'selected.csv'), 'w', encoding='utf-8', newline='\n') as f:
    f.write('# LibraryCorpus commit 3e5ed1facaca955ea3a71e1395ebfc459c6ea866; selection.py\n')
    f.write('library,system_key,copies_dropped\n')
    for pref, lib, key in sorted(keep):
        cp = ';'.join('%s:%s' % (x[1], x[2]) for x, rep in dropped if rep == (pref, lib, key))
        f.write('%s,%s,%s\n' % (lib, key, cp))
print('systems per library (catalog / selected / after dedup):')
for d, name, _ in LIBS:
    tot = con.execute(f"select count(*) from '{D}/{d}/catalog.parquet'").fetchone()[0]
    print('  %-10s %4d  %4d  %4d' % (name, tot, before.get(name, 0), after.get(name, 0)))
print('  %-10s %4s  %4d  %4d' % ('total', '', sum(before.values()), sum(after.values())))
print('copy clusters with >1 selected member: %d; copies dropped: %d; is_copy links: %d' % (clusters_multi, len(dropped), len(links)))
