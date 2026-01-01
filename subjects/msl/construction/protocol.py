"""Step 6 numbers: placement counts and violation grid. Python only, no MMSCORE.
Arriving reading = extreme deviation of the element over the box of the
interval-carrying roots that reach it (all other quantities at nominal)."""
import json, statistics
from report import *

ISO_M = [(0.5, 3, 0.1), (3, 6, 0.1), (6, 30, 0.2), (30, 120, 0.3), (120, 400, 0.5)]   # mm, +-
ISO_F = [(0.5, 3, 0.05), (3, 6, 0.05), (6, 30, 0.1), (30, 120, 0.15), (120, 400, 0.2)]
EPS = [0.01, 0.02, 0.05]


def iso(tab, mm):
    for lo, hi, t in tab:
        if lo <= mm <= hi: return t
    return None


def std_bound_abs_or_rel(unit, nominal):
    """-> (absolute half-width in SI or None, label). Next-tighter class."""
    if unit == 'm':
        t = iso(ISO_F, abs(nominal) * 1e3)
        return (None if t is None else t / 1e3), 'ISO2768-1 f'
    if unit == 'Ohm': return abs(nominal) * 0.02, 'E48 (+-2%)'
    if unit == 'F': return abs(nominal) * 0.05, 'E24 (+-5%)'
    return None, 'none cited'


def run(n, rule='ge2_roots', s_obj=None):
    a, F, R, er, reach = analyse(n, s=s_obj)
    s = a.s
    comp_elems = [f for f in F.frel if f['owner']] if rule != 'all_ge2' else list(F.frel)
    if rule == 'ge2_roots':
        placed = [f for f in comp_elems if len(F.uroots_of(f['target'])) >= 2]
    elif rule == 'all_ge2':      # amended placement: every derived element (component parameter, system value, record field) with >= 2 roots
        placed = [f for f in F.frel if len(F.uroots_of(f['target'])) >= 2]
    elif rule == 'ge1':
        placed = comp_elems
    else:
        placed = [f for f in comp_elems if len(f['uargs']) >= 2]
    rows = []
    for f in placed:
        rs = F.uroots_of(f['target'])
        c, lo, hi = corner_range(F, f['target'], rs)
        dev = max(hi - c, c - lo)
        # linear hw
        e = F.ufull(f['target'])
        nom = {sp.Symbol(sym(k)): float(F.lit[k]) for k in F.lit}
        lin = sum(abs(float(sp.diff(e, sp.Symbol(sym(r))).subs(nom))) * F.hw(r) for r in rs)
        unit = s.pinfo[f['target']]['unit']
        sb, lab = std_bound_abs_or_rel(unit, c)
        rows.append(dict(el=f['target'], nominal=c, unit=unit, roots=rs, dev=dev, lin=lin,
                         rel=dev / abs(c) if c else None, affine=f['affine'] and all(F.fdefs[x]['affine'] for x in f['uargs'] if x in F.fdefs),
                         std_bound=sb, std_label=lab))
    res = dict(system=n, comp_elements=len(comp_elems), placed=len(placed), rows=rows)
    res['std_applicable'] = sum(1 for r in rows if r['std_bound'] is not None)
    res['std_violated'] = sum(1 for r in rows if r['std_bound'] is not None and r['dev'] > r['std_bound'] * (1 + 1e-12))
    for e in EPS:
        res[f'eps{int(e*100)}_violated'] = sum(1 for r in rows if r['rel'] is not None and r['rel'] > e)
    rels = [r['rel'] for r in rows if r['rel'] is not None]
    res['rel_min'] = min(rels) if rels else None
    res['rel_med'] = statistics.median(rels) if rels else None
    res['rel_max'] = max(rels) if rels else None
    return res

if __name__ == '__main__':
    allres = {}
    for rule in ('ge2_roots', 'ge2_direct', 'ge1'):
        print('#### placement:', rule)
        for n in SYSTEMS:
            r = run(n, rule); allres[(rule, n)] = r
            print(f"{n:28s} comp-elements {r['comp_elements']:3d} placed {r['placed']:3d} | std-bound applicable {r['std_applicable']:3d} violated {r['std_violated']:3d} | eps1/2/5 violated {r['eps1_violated']}/{r['eps2_violated']}/{r['eps5_violated']} | rel dev min/med/max", *(None if r[k] is None else round(r[k]*100,2) for k in ('rel_min','rel_med','rel_max')))
    json.dump({f'{k[0]}|{k[1]}': v for k, v in allres.items()}, open('out_protocol.json', 'w'), indent=1, default=str)
