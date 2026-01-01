import json, sys
from analysis import *

def corner_range(F, key, roots):
    """Range of the element over the box of its roots: corner enumeration, refined by
    bounded local optimisation from every corner and the centre (catches interior extrema,
    e.g. a maximum at the nominal point). Not a proven enclosure."""
    import itertools
    from scipy.optimize import minimize
    e = F.ufull(key)
    nom = {sp.Symbol(sym(k)): float(F.lit[k]) for k in F.lit}
    for k in list(F.defs):
        try: nom[sp.Symbol(sym(k))] = float(F.exact(k))
        except Exception: pass
    ctr = [nom[sp.Symbol(sym(r))] for r in roots]
    hws = [F.hw(r) for r in roots]
    fn = sp.lambdify([sp.Symbol(sym(r)) for r in roots], e)
    c = float(fn(*ctr))
    lo = hi = c
    bnds = [(c0 - h, c0 + h) for c0, h in zip(ctr, hws)]
    starts = [[c0 + s_ * h for c0, s_, h in zip(ctr, sg, hws)] for sg in itertools.product((-1, 0, 1), repeat=len(roots))] if len(roots) <= 6 else              [[c0 + s_ * h for c0, s_, h in zip(ctr, sg, hws)] for sg in itertools.product((-1, 1), repeat=len(roots))] + [ctr]
    for x0 in starts:
        v = float(fn(*x0)); lo, hi = min(lo, v), max(hi, v)
    for sign in (1, -1):
        for x0 in starts[:: max(1, len(starts) // 60)]:
            try:
                r = minimize(lambda x: sign * float(fn(*x)), x0, bounds=bnds, method='L-BFGS-B')
                v = float(fn(*r.x)); lo, hi = min(lo, v), max(hi, v)
            except Exception:
                pass
    return c, lo, hi


def analyse(n, hypothetical=None, s=None):
    a = Analysis(n, s); F = Folded(a, True, hypothetical); s = a.s
    R = {}
    comp = lambda k: F.owner(k)
    # --- roots
    R['intervals_total'] = len(s.iv)
    sysroots = [k for k in F.roots if k in s.top]
    R['roots_top'] = len(sysroots)
    R['roots_top_tier'] = dict(collections.Counter(s.iv[k]['tier'] for k in sysroots if k in s.iv))
    R['roots_local'] = len([k for k in F.roots if k not in s.top])
    R['roots_local_tier'] = dict(collections.Counter(s.iv[k]['tier'] for k in F.roots if k not in s.top and k in s.iv))
    R['derived_rows'] = len(s.derived)
    R['core_rel_as_written'] = len(F.rels)
    aw = collections.Counter(b['cls'] for b in F.rels)
    R['as_written'] = dict(aw)
    R['as_written_ops'] = dict(collections.Counter(o for b in F.rels if b['cls']=='nonlinear' for o in b['ops']))
    R['folded_rel'] = len(F.frel)
    R['folded_affine'] = sum(f['affine'] for f in F.frel)
    R['folded_nonlinear'] = sum(not f['affine'] for f in F.frel)
    R['folded_ops'] = dict(collections.Counter(o for f in F.frel if not f['affine'] for o in f['ops']))
    R['folded_edges'] = sum(len(f['uargs']) for f in F.frel)
    R['folded_component_elements'] = sum(1 for f in F.frel if f['owner'])
    R['folded_system_elements'] = sum(1 for f in F.frel if not f['owner'])
    # --- reach
    reach = {}
    for r in F.roots:
        d = F.udesc(r)
        reach[r] = {'elements': sorted(d), 'components': sorted({comp(x) for x in d if comp(x)})}
    R['roots_reach_ge1_component'] = sum(1 for r in F.roots if r in s.top and reach[r]['components'])
    R['roots_reach_ge2_components'] = sorted(r for r in F.roots if r in s.top and len(reach[r]['components']) >= 2)
    # --- reconvergence / cancellation / multi-model
    recon, cancel, cancel_aff, multi_origin, multi_type, multi_pkg = [], [], [], set(), set(), set()
    elem_roots = collections.defaultdict(list)
    for r in F.roots:
        for e, npth in F.unpaths(r).items():
            elem_roots[e].append(r)
            if npth >= 2:
                recon.append((r, e, npth))
                terms = F.upath_terms(r, e)
                sg = {t > 0 for _, t in terms if t != 0}
                if len(sg) == 2: cancel.append((r, e, [round(t, 6) for _, t in terms]))
    origin = lambda k: 'system' if k in s.top and k not in s.records and '.' not in k else (k.split('.')[0] if '.' in k else 'system')
    for e, rs in elem_roots.items():
        if len({origin(r) for r in rs}) >= 2: multi_origin.add(e)
        T = {s.nodes[comp(x)]['type'] for r in rs for x in [r] + sorted(F.udesc(r)) if comp(x)}
        P = {'.'.join(t.split('.')[:2]) for t in T}
        if len(T) >= 2: multi_type.add(e)
        if len(P) >= 2: multi_pkg.add(e)
    R['reconv_pairs'] = len(recon); R['reconv_elements'] = sorted({e for _, e, _ in recon})
    R['reconv_detail'] = recon
    R['cancel_pairs'] = cancel
    R['elements_with_uncertain_root'] = len(elem_roots)
    R['multi_origin'] = len(multi_origin); R['multi_type'] = len(multi_type); R['multi_pkg'] = len(multi_pkg)
    # syntactic multiplicity: uncertain arg appearing >1 times in one expression
    mult = []
    for f in F.frel:
        for x in f['uargs']:
            c = len(re.findall(r'(?<![\w.])' + re.escape(x) + r'(?![\w])', f['expr']))
            if c > 1: mult.append((f['target'], x, c))
    R['syntactic_multiplicity'] = mult
    return a, F, R, elem_roots, reach

if __name__ == '__main__':
    out = {}
    for n in SYSTEMS:
        a, F, R, er, reach = analyse(n)
        out[n] = {k: v for k, v in R.items()}
        print('=====', n)
        for k, v in R.items():
            if k not in ('reconv_detail',): print('  ', k, v)
    json.dump(out, open('out_analysis.json', 'w'), indent=1, default=str)
