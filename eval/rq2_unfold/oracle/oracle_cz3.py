"""Oracle v3: element states per the AMENDED SEMANTICS.md §12.1 (c1289f5).

No MATLAB, no MMSCORE code, no CORA. `tools/oracle_cz.py` (v2) is kept unchanged
for comparison; this file reuses its constrained-zonotope loader, expression
parser, correlation closure and LP, and changes WHAT enters D_e:

                                 v2 (oracle_cz.py)          v3 (this file)
  intermediate elements          their declared bands       FREE variables, fixed
                                 constrain the system       only by their equations
  e's several equations          ranges intersected         imposed JOINTLY (one xi)
  source (A, b) rows             included                   included
  declared correlations          closed transitively        closed transitively
  coefficients                   expression text (6 s.f.)   full-precision
                                                            affine_coeff/affine_offset
                                                            where the relation has
                                                            them, else the expression

  D_e = range of e over { source sets incl. own (A,b) and correlations,
                          every physical equation whose target is in Anc(e) u {e},
                          intermediates and e free }
  B_e = L_e n D_e : the same system plus e's OWN declared set (with its own
        (A,b), and correlations touching it) tied to e's variable.
  Roots: B_e = own declared set; D_e undefined.
Rule edges (operator <= / >=) are excluded throughout (§12.3). Non-affine
equations are not modelled: the target and everything below it is UNMODELLED.

LP (2026-09-30, eval_fix/lp_scaling/PREREG.md): every LP is solved by
lp_xi.lp_range_xi -- the free variables are substituted out exactly (a further
equation of an unknown stays a constraint row over xi), then the objective and
every row are scaled by their largest entry. v2's lp_range left the tiny-width
elements under-reported (satellite tau_srp by 36%, PROBE.md).
"""
import argparse, collections, glob, json, os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import oracle_cz as v2                       # unchanged helpers only
import lp_xi                                 # xi-space + row scaling (eval_fix/lp_scaling/PREREG.md)

TOKEN = v2.TOKEN


def load(fp):
    """v2's loader, plus each relation's full-precision coefficient fields."""
    scs = v2.load(fp)
    raw = json.load(open(fp, encoding='utf-8'))
    ents = [e for e in (raw if isinstance(raw, list) else [raw]) if isinstance(e, dict)]
    for sc, e in zip(scs, [x for x in ents if isinstance(x.get('models'), list)
                           and isinstance(x.get('consistency_relations'), list)]):
        byid = {r.get('id'): r for r in e['consistency_relations'] if isinstance(r, dict)}
        for r in sc['rels']:
            src = byid.get(r['id'], {})
            cf, off = src.get('affine_coeff'), src.get('affine_offset')
            if isinstance(cf, list):
                cf = cf[0] if len(cf) == 1 else None
            r['coeff'] = None if cf is None else float(cf)
            r['offset'] = None if off is None else float(off)
    return scs


NUM = r'(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?'
PAREN_CONST = re.compile(r'\(\s*([+-]?\s*' + NUM + r')\s*\)')
DIV_LIT = re.compile(r'/\s*(' + NUM + r')(?![\w.])')
VAR_TIMES_LIT = re.compile(r'(?<![\w.])([A-Za-z_]\w*)\s*\*\s*(' + NUM + r')(?![\w.])')
LIT_OP_LIT = re.compile(r'(?<![A-Za-z_\d.])(' + NUM + r')\s*([*/])\s*(' + NUM + r')(?![\w.])')


def fold_literals(rhs):
    """Constant folding before parse_linear (v2's parser cannot evaluate a
    product of two literals, nor a parenthesised constant):
      (-2.13)          -> -2.13
      0.5 * 4 * x      -> 2 * x
      0.0158 * 15      -> 0.237
    Left-to-right precedence is kept: a literal whose left neighbour is '/'
    (e.g. the 4 in 'x / 4 * 2') is never folded with what follows it."""
    prev = None
    while prev != rhs:
        prev = rhs
        rhs = PAREN_CONST.sub(lambda m: m.group(1).replace(' ', ''), rhs)
        # division by a literal is multiplication by its reciprocal (left to
        # right: 'x / 4 * 2' -> 'x * 0.25 * 2' -> 'x * 0.5')
        rhs = DIV_LIT.sub(lambda m: m.group(0) if float(m.group(1)) == 0.0
                          else '* ' + repr(1.0 / float(m.group(1))), rhs)
        # v2's parser reads the coefficient BEFORE the name: 'x * 0.5' -> '0.5 * x'
        rhs = VAR_TIMES_LIT.sub(lambda m: m.group(2) + ' * ' + m.group(1), rhs)
        for m in LIT_OP_LIT.finditer(rhs):
            left = rhs[:m.start()].rstrip()
            if left.endswith('/'):
                continue                         # (x / a) * b: keep order
            a, op, b = float(m.group(1)), m.group(2), float(m.group(3))
            if op == '/' and b == 0.0:
                continue
            val = a * b if op == '*' else a / b
            rhs = rhs[:m.start()] + repr(val) + rhs[m.end():]
            break
    return rhs


def equations(sc, dropped):
    """One entry per physical EQUATION = relations sharing (target, expression).
    Coefficients from the full-precision fields when every slot carries them,
    else parsed from the expression. Returns {key: (tgt, {src: coeff}, const, how)}."""
    known = set(sc['cz'])
    groups = collections.OrderedDict()
    for r in sc['rels']:
        if r['rule'] or not r['expr'] or '=' not in r['expr']:
            continue
        groups.setdefault((r['tgt'], r['expr']), []).append(r)
    eqs = {}
    for (tgt, expr), slots in groups.items():
        if all(s['coeff'] is not None and s['offset'] is not None for s in slots):
            co = collections.defaultdict(float)
            for s in slots:
                co[s['src']] += s['coeff']
            eqs[(tgt, expr)] = (tgt, dict(co), sum(s['offset'] for s in slots), 'fields')
            continue
        lhs, rhs = expr.split('=', 1)
        for t in set(TOKEN.findall(expr)):
            if t in sc['sym'] and sc['sym'][t]:
                rhs = re.sub(r'\b%s\b' % re.escape(t), sc['sym'][t], rhs)
        co, cst = v2.parse_linear(fold_literals(rhs), known)
        if co is None:
            dropped.setdefault(tgt, []).append(expr)
            continue
        eqs[(tgt, expr)] = (tgt, co, cst, 'expression')
    return eqs


def ancestors(eqs, names):
    adj = collections.defaultdict(set)
    for (tgt, co, cst, how) in eqs.values():
        for s in co:
            if s != tgt:
                adj[tgt].add(s)
    anc = {}
    for n in names:
        seen, stack = set(), [n]
        while stack:
            for p in adj.get(stack.pop(), ()):
                if p not in seen:
                    seen.add(p)
                    stack.append(p)
        anc[n] = seen
    return anc


def own_rows(sc, names, N):
    """The declared (A, b) rows of the given elements, over their factor columns."""
    A, b = [], []
    for s in names:
        z = sc['cz'].get(s)
        if not z or not z['A']:
            continue
        for row, rhs in zip(z['A'], z['b']):
            full = [0.0] * N
            for j, col in enumerate(z['cols']):
                if j < len(row):
                    full[col] = row[j]
            if any(abs(x) > 1e-15 for x in full) or abs(rhs) > 1e-15:
                A.append(full)
                b.append(rhs)
    return A, b


def state(sc, eqs, anc, e):
    """(B_lo, B_hi, status, D_lo, D_hi) for element e under the amended §12."""
    n = sc['ncols']
    targets = {t for (t, co, cst, how) in eqs.values()}
    closure = set(anc[e])
    mids = sorted(s for s in closure if s in targets)          # free
    roots = sorted(s for s in closure if s not in targets)     # source sets
    var = {s: n + i for i, s in enumerate(mids)}
    var[e] = n + len(mids)
    N = n + len(mids) + 1
    free = list(range(n, N))

    def pad(rows):
        return [r + [0.0] * (N - len(r)) for r in rows]

    root_cols = [c for s in roots for c in sc['cz'][s]['cols']]

    # equation rows: every physical equation whose target is in Anc(e) u {e}
    EA, Eb = [], []
    for (tgt, co, cst, how) in eqs.values():
        if tgt != e and tgt not in closure:
            continue
        row = [0.0] * N
        rhs = cst
        row[var[tgt]] -= 1.0
        for s, cf in co.items():
            if s in var:                                       # free: intermediate (or e)
                row[var[s]] += cf
            else:                                              # root: c + G xi
                z = sc['cz'][s]
                rhs += cf * z['c']
                for j, col in enumerate(z['cols']):
                    row[col] += cf * z['G'][j]
        EA.append(row)
        Eb.append(-rhs)                                        # row . v = -(cst + sum cf c_root)

    def source_block(seed_cols):
        """Own (A,b) rows of every element whose factors are in the transitive
        correlation closure of seed_cols (never an intermediate: its columns
        are not seeded), plus the correlation rows."""
        crow, cb, cols = v2.correlation_rows(sc, seed_cols)
        owners = [s for s, z in sc['cz'].items()
                  if s not in mids and any(c in cols for c in z['cols'])]
        A, b = own_rows(sc, owners, N)
        return A + pad(crow), b + cb

    w = [0.0] * N
    w[var[e]] = 1.0
    SA, Sb = source_block(root_cols)
    dlo, dhi, dst = lp_xi.lp_range_xi(w, 0.0, SA + EA, Sb + Eb, N, free)
    if dst != 'ok':
        return None, None, dst, None, None

    # B_e: the same system plus e's OWN declared set tied to e's variable
    ze = sc['cz'][e]
    SA2, Sb2 = source_block(root_cols + ze['cols'])            # includes e's own (A,b)
    tie = [0.0] * N
    tie[var[e]] = 1.0
    for j, col in enumerate(ze['cols']):
        tie[col] -= ze['G'][j]
    blo, bhi, bst = lp_xi.lp_range_xi(w, 0.0, SA2 + EA + [tie], Sb2 + Eb + [ze['c']], N, free)
    if bst != 'ok':
        return None, None, bst, dlo, dhi
    return blo, bhi, 'ok', dlo, dhi


def retained_from_limits(sc, eqs, e, dlo, dhi):
    """Retained set under SEMANTICS 12.1 third amendment (+ 3a40646), approved
    2026-10-01, Phase 2 OQ-12: B_e = D_e n L_e, with L_e the value limits declared on e
    (rule edges with e on the bounded side; '<=' -> (-inf, b], '>=' -> [b, inf);
    intersected). A declared band is never L_e. A limit's bound must be a fixed
    value: no generator, or a ROOT whose generators are all zero (the converter's
    rule 3). Returns (lo, hi, status), status in ok | empty_retained |
    no_specification | limit_not_fixed. Additive: run() and state() are unchanged."""
    targets = {t for (t, co, cst, how) in eqs.values()}
    lims = [(r['op'], r['tgt']) for r in sc['rels'] if r['rule'] and r['src'] == e]
    if not lims:
        return None, None, 'no_specification'
    lo, hi = -float('inf'), float('inf')
    for op, b in lims:
        z = sc['cz'].get(b)
        fixed = z is not None and (not z['G'] or (b not in targets and all(g == 0 for g in z['G'])))
        if not fixed:
            return None, None, 'limit_not_fixed'
        if op == '<=':
            hi = min(hi, z['c'])
        else:
            lo = max(lo, z['c'])
    blo, bhi = max(dlo, lo), min(dhi, hi)
    if blo > bhi:
        return None, None, 'empty_retained'
    return blo, bhi, 'ok'


def run(sc):
    dropped = {}
    eqs = equations(sc, dropped)
    anc = ancestors(eqs, sc['cz'])
    targets = {t for (t, co, cst, how) in eqs.values()}
    unmodelled = set(dropped)
    changed = True
    while changed:
        changed = False
        for (tgt, co, cst, how) in eqs.values():
            if tgt not in unmodelled and set(co) & unmodelled:
                unmodelled.add(tgt)
                changed = True
    rows = []
    for e in sorted(sc['cz']):
        if e in unmodelled:
            rows.append((e, None, None, 'UNMODELLED', None, None))
            continue
        if e not in targets:                                   # ROOT: B_e = own set
            z = sc['cz'][e]
            n = sc['ncols']
            w, off = v2.element_form(sc, e, n)
            A, b = own_rows(sc, [e], n)
            crow, cb, _ = v2.correlation_rows(sc, z['cols'])
            lo, hi, st = lp_xi.lp_range_xi(w, off, A + crow, b + cb, n)
            rows.append((e, lo, hi, 'root' if st == 'ok' else st, None, None))
            continue
        rows.append((e,) + state(sc, eqs, anc, e))
    return rows, dropped


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--glob', default='data/CPS-MMS-dataset/*.json')
    ap.add_argument('--element', default=None)
    ap.add_argument('--csv', default=None)
    a = ap.parse_args()
    out = []
    for fp in sorted(glob.glob(a.glob)):
        for sc in load(fp):
            res, dropped = run(sc)
            for tgt, lst in sorted(dropped.items()):
                for ex in lst:
                    print('DROPPED %-28s %-12s not affine: %s' % (sc['file'][:28], tgt, ex))
            for (e, lo, hi, st, dlo, dhi) in res:
                if a.element and e != a.element:
                    continue
                out.append((sc['file'], e, lo, hi, st, dlo, dhi))
                print('%-34s %-14s B=[%s, %s] %s%s' % (
                    sc['file'][:34], e, 'None' if lo is None else '%.17g' % lo,
                    'None' if hi is None else '%.17g' % hi, st,
                    '' if dlo is None else '   D=[%.17g, %.17g]' % (dlo, dhi)))
    if a.csv and out:
        import csv as _csv
        with open(a.csv, 'w', newline='', encoding='utf-8') as fh:
            w = _csv.writer(fh)
            w.writerow(['file', 'element', 'B_lo', 'B_hi', 'status', 'D_lo', 'D_hi'])
            w.writerows(out)
        print('\nwrote %s (%d rows)' % (a.csv, len(out)))


if __name__ == '__main__':
    main()
