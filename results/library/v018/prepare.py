"""Step 3 preparation (light): resolve every derived quantity of the 82 selected systems into a closed form in the
259 sources, classify it linear / nonlinear in its sources, trace paths, and measure declared-bound coverage.
LibraryCorpus commit 3e5ed1fa (read-only export). Writes quantities.json, coverage.csv, source_bounds.csv here.
usage: python -B prepare.py <export dir>"""
import json
import os
import re
import sys
from collections import defaultdict

import duckdb
import sympy as sp

D = sys.argv[1].replace('\\', '/')
OUT = os.path.dirname(os.path.abspath(__file__))
LIB = {'MSL': 'msl', 'Buildings': 'buildings', 'AixLib': 'aixlib', 'IDEAS': 'ideas'}
CONST = {'pi': sp.pi, 'Modelica.Constants.pi': sp.pi, 'Modelica.Constants.e': sp.E,
         'Modelica.Constants.g_n': sp.Float(9.80665), 'Modelica.Constants.sigma': sp.Float(5.670374419e-8),
         'Modelica.Constants.R': sp.Float(8.31446261815324), 'Modelica.Constants.k': sp.Float(1.380649e-23),
         'Modelica.Constants.mu_0': sp.Float(1.25663706212e-6), 'Modelica.Constants.epsilon_0': sp.Float(8.8541878128e-12),
         'Modelica.Constants.T_zero': sp.Float(-273.15)}

con = duckdb.connect()
sel = [l.strip().split(',')[:2] for l in open(os.path.join(OUT, 'selected.csv')) if not l.startswith(('#', 'library'))]
con.execute("create table s(library varchar, system_key varchar)")
con.executemany("insert into s values (?,?)", sel)


def q(owner, kind, name):
    return name if kind == 'system' or not owner else owner + '.' + name


def tab(t, extra=''):
    parts = [f"select '{L}' library, x.* from '{D}/{d}/{t}.parquet' x join s on s.library='{L}' and s.system_key=x.system_key {extra}"
             for L, d in LIB.items()]
    return con.execute(' union all '.join(parts)).df()


src = con.execute(f"select * from read_csv_auto('{OUT}/sources_intervals.csv')").df()
der, par, edges, roots = tab('derived'), tab('params'), tab('edges'), tab('roots')

quantities, problems = [], []
for (L, key), dg in der.groupby(['library', 'system_key']):
    S = src[(src.library == L) & (src.system_key == key)]
    sym_src = {q(r.owner, r.owner_kind, r.name): r for r in S.itertuples()}
    P = par[(par.library == L) & (par.system_key == key)]
    pval, via_binding = {}, {}
    for r in P.itertuples():
        if r.value == r.value:                       # not NaN
            pval[q(r.model_id, 'model' if r.model_id else 'system', r.name)] = float(r.value)
    R = roots[(roots.library == L) & (roots.system_key == key)]
    for r in R.itertuples():                         # system-level / record parameters that are not sources
        n = q(r.owner, r.owner_kind, r.name)
        if n not in pval and r.value == r.value:
            pval[n] = float(r.value)
    for r in P.itertuples():                         # a system parameter known only through a binding (value_raw = its name)
        if r.value == r.value and r.value_raw and r.value_raw not in pval and re.fullmatch(r'[A-Za-z_][A-Za-z_0-9.]*', r.value_raw):
            via_binding.setdefault(r.value_raw, float(r.value))
    dmap = {q(r.owner, r.owner_kind, r.name): r for r in dg.itertuples()}
    symbols = {n: sp.Symbol('s%d' % i) for i, n in enumerate(sorted(sym_src))}
    cache = {}

    def resolve(name, stack=()):
        if name in symbols:
            return symbols[name]
        if name in cache:
            return cache[name]
        if name in stack:
            raise ValueError('cycle at ' + name)
        if name in dmap:
            r = dmap[name]
            deps = [d.strip() for d in (r.depends_on or '').split(',') if d.strip()]
            expr = r.expression.replace('^', '**')
            subs = {}
            for tok in sorted(set(re.findall(r'[A-Za-z_][A-Za-z_0-9.]*', expr)), key=len, reverse=True):
                if tok in ('sqrt', 'sin', 'cos', 'exp', 'log', 'abs'):
                    continue
                if tok in CONST:
                    subs[tok] = CONST[tok]; continue
                known = lambda n: n != name and (n in dmap or n in symbols or n in pval)   # noqa: E731
                cand = [d for d in deps if (d == tok or d.endswith('.' + tok)) and known(d)]
                # a model's binding is a modifier, evaluated in the system scope; a record's own declarations are
                # evaluated in the record scope
                scoped = (r.owner + '.' + tok) if r.owner_kind == 'record' and r.owner else None
                if scoped and known(scoped):
                    target = scoped                      # the record's own parameter
                elif known(tok):
                    target = tok                         # system level
                elif cand:
                    target = cand[0]
                elif tok in via_binding:
                    flags.add('value_via_binding:' + tok)
                    subs[tok] = sp.Float(via_binding[tok]); continue
                else:
                    raise ValueError('unresolved %s in %s' % (tok, name))
                subs[tok] = resolve(target, stack + (name,))
            local = {}
            pexpr = expr
            for i, (tok, val) in enumerate(subs.items()):
                ph = '__t%d' % i
                pexpr = re.sub(r'(?<![A-Za-z_0-9.])' + re.escape(tok) + r'(?![A-Za-z_0-9.])', ph, pexpr)
                local[ph] = val
            val = sp.sympify(pexpr, locals=local)
            cache[name] = val
            return val
        if name in pval:
            return sp.Float(pval[name])
        raise ValueError('unknown symbol ' + name)

    inv = {v: k for k, v in symbols.items()}
    for name, r in dmap.items():
        flags = set()
        try:
            f = resolve(name)
        except Exception as e:  # noqa: BLE001
            problems.append((L, key, name, str(e)))
            continue
        fs = sorted(f.free_symbols, key=lambda x: x.name)
        if not fs:
            continue                                  # does not depend on any source
        lin = all(sp.simplify(sp.diff(f, a, b)) == 0 for a in fs for b in fs)
        quantities.append(dict(library=L, system_key=key, quantity=name, owner=r.owner, owner_kind=r.owner_kind,
                               attr=r.name, expression=r.expression, value=None if r.value != r.value else float(r.value),
                               closed_form=str(f), sources=[inv[x] for x in fs], linear=bool(lin),
                               tier_would_be=r.tier_would_be, rule_would_be=r.rule_would_be,
                               symbol_map={x.name: inv[x] for x in fs}, flags=sorted(flags)))

# traced paths: derived dependency paths source -> quantity (count of distinct paths in the derived DAG)
json.dump(dict(commit='3e5ed1facaca955ea3a71e1395ebfc459c6ea866', quantities=quantities, problems=problems),
          open(os.path.join(OUT, 'quantities.json'), 'w', encoding='utf-8'), indent=1)

# coverage of declared bounds: derived quantities (consumer parameters included) and sources
decl = par[par.range_source == 'declared']
bounds = {}
for r in decl.itertuples():
    k = (r.library, r.system_key, q(r.model_id, 'model' if r.model_id else 'system', r.name))
    bounds[k] = (r.range_min if r.range_min == r.range_min else None, r.range_max if r.range_max == r.range_max else None,
                 r.range_min_raw, r.range_max_raw)
rows = []
for x in quantities:
    b = bounds.get((x['library'], x['system_key'], x['quantity']))
    if b and (b[0] is not None or b[1] is not None):
        kind = 'two-sided' if (b[0] is not None and b[1] is not None) else (
            'sign-only' if (b[0] == 0 and b[1] is None) or (b[1] == 0 and b[0] is None) else 'one-sided')
        rows.append((x['library'], x['system_key'], x['quantity'], kind, b[0], b[1], b[2], b[3]))
with open(os.path.join(OUT, 'coverage.csv'), 'w', encoding='utf-8') as f:
    f.write('library,system_key,quantity,bound_kind,range_min,range_max,range_min_raw,range_max_raw\n')
    for r in rows:
        f.write(','.join('' if v is None else str(v) for v in r) + '\n')
sb = []
for r in src.itertuples():
    b = bounds.get((r.library, r.system_key, q(r.owner, r.owner_kind, r.name)))
    if b and (b[0] is not None or b[1] is not None):
        sb.append((r.library, r.system_key, q(r.owner, r.owner_kind, r.name), b[0], b[1]))
with open(os.path.join(OUT, 'source_bounds.csv'), 'w', encoding='utf-8') as f:
    f.write('library,system_key,source,range_min,range_max\n')
    for r in sb:
        f.write(','.join('' if v is None else str(v) for v in r) + '\n')

nsys = len({(x['library'], x['system_key']) for x in quantities})
print('quantities depending on >=1 source: %d in %d systems; resolution problems: %d' % (len(quantities), nsys, len(problems)))
print('linear %d, nonlinear %d' % (sum(x['linear'] for x in quantities), sum(not x['linear'] for x in quantities)))
by = defaultdict(lambda: [0, 0])
for x in quantities:
    by[x['library']][0 if x['linear'] else 1] += 1
print('per library (linear, nonlinear):', dict(by))
used = {(x['library'], x['system_key'], s) for x in quantities for s in x['sources']}
print('sources reaching >=1 quantity: %d of %d' % (len(used), len(src)))
cov = defaultdict(set); covq = defaultdict(int)
for r in rows:
    cov[r[3]].add((r[0], r[1])); covq[r[3]] += 1
for k in ('two-sided', 'one-sided', 'sign-only'):
    print('declared bounds %-9s: %d quantities in %d systems' % (k, covq[k], len(cov[k])))
print('source bounds (declared on sources): %d' % len(sb))
for p in problems[:10]:
    print('  problem:', p)
