"""Oracle v2 — element interval hulls from the corpus read as CONSTRAINED
ZONOTOPES, per SEMANTICS.md §12 and §12.7.

No MATLAB, no MMSCORE code, no CORA. Independent ground truth by construction:
it re-derives everything from the corpus JSON and shares no code path with the
implementation it checks. `tools/oracle_lp.py` is left intact; this is a
separate file.

WHAT CHANGES FROM oracle_lp.py

  element encoding   [min, max] box            ->  {c + G xi : A xi = b, |xi| <= 1}
  own A, b           ignored                   ->  INCLUDED
  correlations       ignored                   ->  declared rows, closed transitively

`min`/`max` are descriptive metadata the loader never reads. On 98 elements they
disagree with the zonotope, and on 95 of those by exactly (sum|G| + constrained)/2
-- the `corr=True` builder artefact (G = [hw, 0.4hw] with A = [[1,1]], b = [0],
so sum|G| = 1.4hw and the realised half-width is 0.6hw). The zonotope is
normative; see eval_fix/MINMAX_AUDIT.md.

THE VARIABLES ARE FACTORS, NOT ELEMENTS

oracle_lp.py used one variable per element with a box bound. That cannot express
a within-source constraint, so it was looser than MMSCORE on exactly the elements
that have one. Here the LP variables are the FACTORS xi (one per generator
column, global index), each in [-1, 1]; an element's value is the affine form
c_i + G_i xi. Relations and correlations are equality rows over xi. This is the
same coefficient system SEMANTICS.md §12 describes, so the projection onto an
element is its exact interval hull.

MODES

  --ancestor  (default)  §12: relations of Anc(e) u {e} and the admissible sets
                         of Anc(e) only. D_e excludes e's own set; B_e = L_e n D_e.
  --global               every relation and every set at once, for comparison.

RULE EDGES (operator <= or >=) ARE EXCLUDED IN EVERY MODE, per §12.3.
"""
import argparse, collections, glob, json, os, re, sys

try:
    from scipy.optimize import linprog
except ImportError:
    sys.exit("scipy is required: pip install scipy")

TOKEN = re.compile(r'(?<![0-9.])[A-Za-z_]\w*')      # not the e of 1.5e-3
EXP = re.compile(r'(?<=[0-9.])[eE]([+-])(?=[0-9])')
TOL = 1e-9


# ----------------------------------------------------------------- parsing

def parse_linear(rhs, known):
    """rhs -> ({name: coeff}, constant), or (None, None) if not affine.

    The exponent sign is protected before splitting on '+', otherwise
    '-1.274e-10' becomes '+-1.274e+-10' and an affine relation is silently
    reclassified as nonlinear.
    """
    s = EXP.sub(lambda m: '\x00P' if m.group(1) == '+' else '\x00M', rhs)
    s = s.replace('-', '+-')
    coeffs = collections.defaultdict(float)
    const = 0.0
    for part in s.split('+'):
        part = part.replace('\x00P', 'e+').replace('\x00M', 'e-').strip()
        if not part:
            continue
        names = [t for t in TOKEN.findall(part) if t in known]
        if len(names) > 1:
            return None, None                       # product of two variables
        if not names:
            try:
                const += float(part)
            except ValueError:
                return None, None
            continue
        nm = names[0]
        div = 1.0
        if '/' in part:                             # division by a LITERAL is affine
            head, _, tail = part.partition('/')
            if TOKEN.search(tail):
                return None, None
            try:
                div = float(tail.strip())
            except ValueError:
                return None, None
            if div == 0.0:
                return None, None
            part = head
        lead = part.split('*')[0].strip() if '*' in part else part.replace(nm, '').strip()
        if lead in ('', '+'):
            c = 1.0
        elif lead == '-':
            c = -1.0
        else:
            try:
                c = float(lead)
            except ValueError:
                return None, None
        coeffs[nm] += c / div
    return dict(coeffs), const


def load(fp):
    """Read a scenario as constrained zonotopes over a GLOBAL factor space."""
    out = []
    raw = json.load(open(fp, encoding='utf-8'))
    for e in (raw if isinstance(raw, list) else [raw]):
        if not isinstance(e, dict):
            continue
        ms = e.get('models')
        crs = e.get('consistency_relations')
        if not isinstance(ms, list) or not isinstance(crs, list):
            continue

        sym, cz, order = {}, {}, []
        cursor = 0
        for m in ms:
            if not isinstance(m, dict):
                continue
            for el in (m.get('elements') or []):
                if not isinstance(el, dict):
                    continue
                s = el.get('symbol')
                sym[el.get('id')] = s
                u = el.get('uncertainty') or {}
                z = u.get('zonotope') or {}
                G = z.get('G')
                c = z.get('center')
                if c is None:                       # fixed_value element
                    c = 0.0 if el.get('fixed_value') is None else float(el['fixed_value'])
                    G = []
                G = [float(x) for x in (G or [])]
                A = z.get('A')
                b = z.get('b')
                if not isinstance(A, list) or len(A) == 0:
                    A = []
                elif not isinstance(A[0], list):
                    A = [A]
                A = [[float(x) for x in r] for r in A]
                if b is None:
                    b = []
                elif not isinstance(b, list):
                    b = [b]
                b = [float(x) for x in b]
                cols = list(range(cursor, cursor + len(G)))
                cursor += len(G)
                cz[s] = dict(c=float(c), G=G, A=A, b=b, cols=cols)
                order.append(s)

        # declared correlation rows, over the SAME global factor space
        corr = []
        for cr in (e.get('correlations') or []):
            if not isinstance(cr, dict):
                continue
            srcs = cr.get('sources') or []
            rho = float(cr.get('rho', 0.0))
            sgn = float(cr.get('sign', 1))
            corr.append(dict(id=cr.get('id'), sources=list(srcs), rho=rho, sign=sgn))

        rels = []
        for r in crs:
            if not isinstance(r, dict):
                continue
            rels.append(dict(id=r.get('id'), src=sym.get(r.get('from_element_id')),
                             tgt=sym.get(r.get('to_element_id')),
                             expr=(r.get('expression') or '').strip(),
                             op=r.get('operator'),
                             rule=r.get('operator') in ('<=', '>=')))

        out.append(dict(file=os.path.basename(fp), sid=e.get('scenario_id'),
                        sym=sym, cz=cz, order=order, rels=rels, corr=corr,
                        ncols=cursor))
    return out


def equations(sc, dropped=None):
    """Physical equations in SYMBOL space. Nonlinear ones are recorded, never
    silently dropped."""
    if dropped is None:
        dropped = {}
    known = set(sc['cz'])
    id2sym = sc['sym']
    eqs = {}
    for r in sc['rels']:
        if r['rule'] or not r['expr'] or '=' not in r['expr']:
            continue
        lhs, rhs = r['expr'].split('=', 1)
        for t in set(TOKEN.findall(r['expr'])):
            if t in id2sym and id2sym[t]:
                lhs = re.sub(r'\b%s\b' % re.escape(t), id2sym[t], lhs)
                rhs = re.sub(r'\b%s\b' % re.escape(t), id2sym[t], rhs)
        tgt = lhs.strip()
        if tgt not in known:
            tgt = r['tgt']
        co, cst = parse_linear(rhs, known)
        if co is None:
            dropped.setdefault(tgt, []).append((r['id'], r['expr']))
            continue
        eqs[(tgt, rhs.strip())] = (tgt, co, cst, r['id'])
    return eqs


def ancestors(sc, eqs):
    adj = collections.defaultdict(set)
    for (t, _), (tt, co, cst, rid) in eqs.items():
        for s in co:
            if s != tt:
                adj[tt].add(s)
    anc = {}
    for n in sc['cz']:
        seen, stack = set(), [n]
        while stack:
            u = stack.pop()
            for p in adj.get(u, ()):
                if p not in seen:
                    seen.add(p)
                    stack.append(p)
        anc[n] = seen
    return anc


# --------------------------------------------------------------------- LP

def build(sc, eqs, closure, target_rhs=None):
    """Equality rows over the global factor space for the elements in `closure`.

    Returns (A_eq, b_eq, ncols). Each element contributes its OWN A,b block
    (the constrained part of its declared set), and each equation whose target
    is inside the closure contributes one row.
    """
    n = sc['ncols']
    A, b = [], []

    for s in closure:
        z = sc['cz'].get(s)
        if not z or not z['A']:
            continue
        for row, rhs in zip(z['A'], z['b']):
            full = [0.0] * n
            for j, col in enumerate(z['cols']):
                if j < len(row):
                    full[col] = row[j]
            if any(abs(x) > 1e-15 for x in full) or abs(rhs) > 1e-15:
                A.append(full)
                b.append(rhs)

    for (t, _), (tt, co, cst, rid) in eqs.items():
        if tt not in closure:
            continue
        zt = sc['cz'].get(tt)
        if not zt:
            continue
        full = [0.0] * n
        rhs = cst - zt['c']
        for j, col in enumerate(zt['cols']):
            full[col] -= zt['G'][j]
        for s, cf in co.items():
            zs = sc['cz'].get(s)
            if not zs:
                continue
            rhs += cf * zs['c']
            for j, col in enumerate(zs['cols']):
                full[col] += cf * zs['G'][j]
        if any(abs(x) > 1e-15 for x in full) or abs(rhs) > 1e-15:
            A.append(full)
            b.append(-rhs)
    return A, b, n


def correlation_rows(sc, closure_cols):
    """Declared correlation rows touching the closure's factors, closed
    transitively (SEMANTICS.md §12.7). Returns (rows, b, grown_cols).

    A marginal-preserving shared-factor row with rho = 1 ties the two sources'
    factors: xi_a = sign * xi_b.
    """
    n = sc['ncols']
    cols = set(closure_cols)
    rows, b = [], []
    taken = set()
    changed = True
    while changed:
        changed = False
        for i, cr in enumerate(sc['corr']):
            if i in taken:
                continue
            touched = []
            for s in cr['sources']:
                z = sc['cz'].get(s)
                if z:
                    touched.extend(z['cols'])
            if not any(c in cols for c in touched):
                continue
            taken.add(i)
            changed = True
            cols.update(touched)
            if abs(cr['rho'] - 1.0) > 1e-12 or len(cr['sources']) < 2:
                continue                    # only rho = 1 ties factors exactly
            base = sc['cz'].get(cr['sources'][0])
            for s in cr['sources'][1:]:
                z = sc['cz'].get(s)
                if not z or not base or not z['cols'] or not base['cols']:
                    continue
                row = [0.0] * n
                row[base['cols'][0]] = 1.0
                row[z['cols'][0]] = -cr['sign']
                rows.append(row)
                b.append(0.0)
    return rows, b, cols


def lp_range(w, off, A, b, n, free_cols=None):
    lo = hi = None
    lb = [-1.0] * n
    ub = [1.0] * n
    if free_cols:
        for c in free_cols:
            lb[c] = None
            ub[c] = None
    bounds = list(zip(lb, ub))
    Aeq = A if A else None
    beq = b if b else None
    r1 = linprog(w, A_eq=Aeq, b_eq=beq, bounds=bounds, method='highs')
    r2 = linprog([-x for x in w], A_eq=Aeq, b_eq=beq, bounds=bounds, method='highs')
    if r1.status == 2 or r2.status == 2:
        return None, None, 'empty'
    if not (r1.success and r2.success):
        return None, None, 'solver_failure'
    return r1.fun + off, -r2.fun + off, 'ok'


def element_form(sc, s, n):
    """w, off such that the element's value is w.xi + off."""
    z = sc['cz'][s]
    w = [0.0] * n
    for j, col in enumerate(z['cols']):
        w[col] = z['G'][j]
    return w, z['c']


def run(sc, mode):
    dropped = {}
    eqs = equations(sc, dropped)
    anc = ancestors(sc, eqs)
    unmodelled = set(dropped)
    changed = True
    while changed:
        changed = False
        for (t, _), (tt, co, cst, rid) in eqs.items():
            if tt not in unmodelled and (set(co) & unmodelled):
                unmodelled.add(tt)
                changed = True

    rows = []
    for e in sorted(sc['cz']):
        if e in unmodelled:
            rows.append((e, None, None, 'UNMODELLED', None, None))
            continue
        if mode == 'global':
            closure = set(sc['cz'])
        else:
            closure = set(anc[e])
        cols = []
        for s in closure:
            cols.extend(sc['cz'][s]['cols'])
        A, b, n = build(sc, eqs, closure)
        crows, cb, _ = correlation_rows(sc, cols)
        A = A + crows
        b = b + cb

        has_eq = any(t == e for (t, _) in eqs)
        w, off = element_form(sc, e, n)
        if not has_eq:
            # ROOT: nothing arrives; B_e is its own declared set
            z = sc['cz'][e]
            A2, b2, _ = build(sc, eqs, {e})
            crows2, cb2, _ = correlation_rows(sc, z['cols'])
            lo, hi, st = lp_range(w, off, A2 + crows2, b2 + cb2, n)
            rows.append((e, lo, hi, 'root' if st == 'ok' else st, None, None))
            continue

        # D_e : what ARRIVES, i.e. the range of e's own EQUATION over the
        # closure. It is not the range of e's own affine form -- e's generators
        # are its declared set, which D_e must exclude, and freeing them while
        # the objective still references them makes the LP unbounded. Alternative
        # determinations intersect (SEMANTICS.md §3).
        dlo, dhi, dst = -float('inf'), float('inf'), 'ok'
        for (t, _), (tt, co, cst, rid) in eqs.items():
            if tt != e:
                continue
            wr = [0.0] * n
            offr = cst
            for sname, cf in co.items():
                zs = sc['cz'].get(sname)
                if not zs:
                    continue
                offr += cf * zs['c']
                for j, col in enumerate(zs['cols']):
                    wr[col] += cf * zs['G'][j]
            lo_t, hi_t, st_t = lp_range(wr, offr, A, b, n)
            if st_t != 'ok':
                dst = st_t
                break
            dlo = max(dlo, lo_t)
            dhi = min(dhi, hi_t)
        if dst == 'ok' and dlo > dhi:
            dst = 'empty'
        if dst != 'ok':
            rows.append((e, None, None, dst, None, None))
            continue
        # B_e = L_e n D_e, with L_e the element's own declared set
        A3, b3, _ = build(sc, eqs, closure | {e})
        crows3, cb3, _ = correlation_rows(sc, cols + sc['cz'][e]['cols'])
        blo, bhi, bst = lp_range(w, off, A3 + crows3, b3 + cb3, n)
        if bst != 'ok':
            rows.append((e, None, None, bst, dlo, dhi))
            continue
        rows.append((e, blo, bhi, 'ok', dlo, dhi))
    return rows, dropped


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--mode', choices=['ancestor', 'global'], default='ancestor')
    ap.add_argument('--glob', default='data/CPS-MMS-dataset/*.json')
    ap.add_argument('--element', default=None)
    ap.add_argument('--csv', default=None)
    a = ap.parse_args()

    out = []
    for fp in sorted(glob.glob(a.glob)):
        for sc in load(fp):
            res, dropped = run(sc, a.mode)
            for tgt, lst in sorted(dropped.items()):
                for rid, ex in lst:
                    print('DROPPED %-28s %-6s %-12s not affine: %s'
                          % (sc['file'][:28], rid, tgt, ex))
            for (e, lo, hi, st, dlo, dhi) in res:
                if a.element and e != a.element:
                    continue
                out.append((sc['file'], e, lo, hi, st, dlo, dhi))
                print('%-34s %-14s [%s, %s] %s%s'
                      % (sc['file'][:34], e,
                         'None' if lo is None else '%.12g' % lo,
                         'None' if hi is None else '%.12g' % hi, st,
                         '' if dlo is None else '   D=[%.12g, %.12g]' % (dlo, dhi)))
    if a.csv and out:
        import csv as _csv
        with open(a.csv, 'w', newline='', encoding='utf-8') as fh:
            w = _csv.writer(fh)
            w.writerow(['file', 'element', 'B_lo', 'B_hi', 'status', 'D_lo', 'D_hi'])
            w.writerows(out)
        print('\nwrote %s (%d rows)' % (a.csv, len(out)))


if __name__ == '__main__':
    main()
