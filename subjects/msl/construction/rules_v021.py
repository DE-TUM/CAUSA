"""MSL scoping rules, v0.2.2 strict package (RULE_PROTOCOL.md Amendment 2).

Deterministic; reads only the converted JSONs. Writes msl/rq3_spec/rules_v021.csv.
  1. Placement (Amendment 1, unchanged): every derived element (target of a
     physical relation) reached by >= 2 distinct roots carrying a nonzero declared
     width. Checked against rq3_spec/placement_counts_v021.csv (column `placed`):
     the script stops on any mismatch.
  2. Copies (Amendment 2, decision 2): an element whose only defining relation is
     the identity `X = 1.0*Y + 0.0` from another placed element is a copy of Y;
     chains collapse. One rule set per class, placed on the class representative
     (the member with a non-identity defining relation).
  3. Bounds (decisions 1 and 3), on |nominal| (the element's declared centre):
       eps grid  {1, 2, 5, 10} % for every quantity;
       B-std     one IEC 60063 class tighter than the class the physical
                 component's declared interval cites, ONLY for a quantity that sets
                 a resistor or capacitor component value: Ohm E24 (+-5 %) -> E48
                 (+-2 %); F E12 (+-10 %) -> E24 (+-5 %). A quantity whose unit is
                 Ohm or F but which is not a component value (e.g. a controller
                 gain) gets the grid only.
  4. No source-specific rule (decision 4: no engineering reason per input is
     stated) and no retained reading (decision 5: the library declares no
     admissible limit beyond min = 0).
usage: python rules_v021.py
"""
import csv, io, json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
STRICT = os.path.join(HERE, 'scenarios_json_v021')
EPS = [0.01, 0.02, 0.05, 0.10]
# quantity (representative) -> (component it sets, class cited by that component kind, tighter class, half-width fraction)
STD = {('SignalGenerator', 'R2'): ('r2 (Resistor.R)', 'E24 +-5 %', 'E48 +-2 %', 0.02),
       ('SignalGenerator', 'C'): ('c (Capacitor.C)', 'E12 +-10 %', 'E24 +-5 %', 0.05)}
IDENT = re.compile(r'^\s*(\w+)\s*=\s*1(?:\.0*)?\s*\*\s*(\w+)\s*\+\s*0(?:\.0*)?\s*$')


def width(x):
    z = (x.get('uncertainty') or {}).get('zonotope') or {}
    flat = []
    for r in (z.get('G') or []):
        flat += r if isinstance(r, list) else [r]
    return sum(abs(v) for v in flat)


def system(path):
    e = json.load(io.open(path, encoding='utf-8')); e = e[0] if isinstance(e, list) else e
    els = {x['id']: x for m in e['models'] for x in m['elements']}
    sym = {i: x['symbol'] for i, x in els.items()}
    by = {x['symbol']: x for x in els.values()}
    preds, exprs = {}, {}
    for r in e['consistency_relations']:
        if r.get('upr_type') == 'constraint_based':
            continue
        t = sym[r['to_element_id']]
        preds.setdefault(t, set()).add(sym[r['from_element_id']])
        exprs.setdefault(t, set()).add(r['expression'])
    roots = {s for s in by if s not in preds and width(by[s]) > 0}
    memo = {}
    def reach(s, path=()):
        if s in memo:
            return memo[s]
        out = {s} if s in roots else set()
        for p in preds.get(s, ()):
            if p not in path:
                out |= reach(p, path + (s,))
        memo[s] = out
        return out
    placed = sorted(s for s in preds if len(reach(s)) >= 2)
    return by, exprs, placed, reach


counts = {r['folder']: int(r['placed']) for r in csv.DictReader(io.open(os.path.join(HERE, 'rq3_spec', 'placement_counts_v021.csv'), encoding='utf-8'))}
rows, n_placed, n_classes = [], 0, 0
for f in sorted(os.listdir(STRICT)):
    if not f.endswith('_mms.json'):
        continue
    sysn = f[:-len('_mms.json')]
    by, exprs, placed, reach = system(os.path.join(STRICT, f))
    if len(placed) != counts.get(sysn, -1):
        sys.exit('%s: %d placed, placement_counts_v021.csv says %s' % (sysn, len(placed), counts.get(sysn)))
    n_placed += len(placed)
    parent = {}
    for s in placed:
        ex = exprs[s]
        m = IDENT.match(next(iter(ex))) if len(ex) == 1 else None
        if m and m.group(1) == s and m.group(2) in placed:
            parent[s] = m.group(2)
    def rep(s):
        while s in parent:
            s = parent[s]
        return s
    classes = {}
    for s in placed:
        classes.setdefault(rep(s), []).append(s)
    for q in sorted(classes):
        n_classes += 1
        x = by[q]; z = (x.get('uncertainty') or {}).get('zonotope') or {}
        c = z.get('center'); c = c[0] if isinstance(c, list) else c
        base = dict(system=sysn, quantity=q, copies=';'.join(sorted(m for m in classes[q] if m != q)), unit=x.get('unit', ''),
                    nominal=repr(float(c)), roots=';'.join(sorted(reach(q))), n_roots=len(reach(q)),
                    definition=next(iter(exprs[q])))
        for e in EPS:
            rows.append(dict(base, rule_id='R-MSL-%s-%s-eps%d' % (sysn, q, round(e * 100)), bound_family='eps_grid',
                             bound_basis='%d %% of |nominal|' % round(e * 100), bound=repr(e * abs(float(c)))))
        if (sysn, q) in STD:
            comp, cited, tighter, frac = STD[(sysn, q)]
            rows.append(dict(base, rule_id='R-MSL-%s-%s-std' % (sysn, q), bound_family='B_std',
                             bound_basis='%s: %s -> %s (IEC 60063)' % (comp, cited, tighter), bound=repr(frac * abs(float(c)))))
cols = ['rule_id', 'system', 'quantity', 'copies', 'unit', 'nominal', 'roots', 'n_roots', 'definition', 'bound_family', 'bound_basis', 'bound']
with io.open(os.path.join(HERE, 'rq3_spec', 'rules_v021.csv'), 'w', encoding='utf-8', newline='\n') as fo:
    w = csv.DictWriter(fo, fieldnames=cols, lineterminator='\n'); w.writeheader(); w.writerows(rows)
print('placed %d elements -> %d quantities -> %d rules (%d eps-grid, %d B-std)' % (
    n_placed, n_classes, len(rows), sum(r['bound_family'] == 'eps_grid' for r in rows), sum(r['bound_family'] == 'B_std' for r in rows)))
