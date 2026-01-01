#!/usr/bin/env python
"""Convert one ICSA scenario folder (MSL parameter-binding layer) to the MMSCORE
scenario JSON read by src/dataprep/load_mms_scenario.m. Python only; does not
run MMSCORE or MATLAB.

  python msl_to_mmscore.py [--all-bindings] [--hypothetical EPS] [--out DIR] [SYSTEM ...]

Reduction applied (also recorded in each output's provenance):
  * only interval-carrying parameters, and parameters with an interval-carrying
    ancestor, become elements; everything else is folded to its exact nominal;
  * one binary relation per uncertain argument, all carrying the same equation
    (the rebuilt-corpus encoding that src/trace/equation_key.m canonicalises);
  * affine bindings get affine_coeff (that argument's coefficient) and
    affine_offset (the equation's constant, first slot only);
  * nonlinear bindings carry no affine_coeff and an operator_note
    'nonlinear:taylor_enclosure'.
"""
import argparse, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from report import *

HERE = os.path.dirname(os.path.abspath(__file__))
PIN = '4c40388dde27ccb6702cea876adbf54c76d75b97'


def g17(x):
    x = float(x)
    return repr(0.0 if x == 0 else x)


def nom_of(F, k):
    try:
        return float(F.exact(k))
    except Exception:
        return None


def convert(name, core_only=True, hyp=None, s_obj=None):
    a = Analysis(name, s_obj)
    F = Folded(a, core_only, hyp)
    s = a.s
    keys = sorted(F.U | set(F.roots))
    nom = {k: nom_of(F, k) for k in keys}
    nomsym = {sp.Symbol(sym(k)): v for k, v in nom.items() if v is not None}
    elems, model_of = {}, {}
    for k in keys:
        o = F.owner(k)
        if o:
            mid = o
        elif k in s.top and k.split('.')[0] in s.records:
            mid = k.split('.')[0]
        else:
            mid = 'SYSTEM'
        model_of[k] = mid
        c = nom[k]
        unit = (s.iv[k]['unit'] if k in s.iv else s.pinfo.get(k, {}).get('unit', '')) or ''
        if k in F.roots:
            hw = F.hw(k)
            src = (f"{s.iv[k]['tier']} tier, rule {s.iv[k]['rule']}: {s.iv[k].get('reference') or 'default rule'}"
                   if k in s.iv else f'HYPOTHETICAL +-{hyp*100:g}% of nominal (not in overlay)')
            unc = dict(min=c - hw, max=c + hw, type='interval', source=src,
                       zonotope=dict(type='constrained_zonotope', center=c, G=[hw], A=[], b=[]))
            cat = 'parametric'
        else:
            unc = dict(min=c, max=c, type='derived',
                       source='derived by binding; native width not set (arrives via relations)',
                       zonotope=dict(type='constrained_zonotope', center=c, G=[], A=[], b=[]))
            cat = 'derived'
        e = dict(id=sym(k), name=k, symbol=sym(k), unit=unit, uncertainty=unc,
                 classification=dict(uncertainty_category=cat, source_domain='modelica_msl'))
        if cat == 'derived':
            rs = F.uroots_of(k)
            if rs:
                ex = F.ufull(k)
                e['expected_linear_arriving_half_width'] = sum(
                    abs(float(sp.diff(ex, sp.Symbol(sym(r))).subs(nomsym))) * F.hw(r) for r in rs)
        elems[k] = e
    models = {}
    for k, e in elems.items():
        mid = model_of[k]
        typ = s.nodes[mid]['type'] if mid in s.nodes else ('SystemParameters' if mid == 'SYSTEM' else 'ParameterRecord')
        models.setdefault(mid, dict(id=mid, name=mid, type=typ, elements=[]))['elements'].append(e)
    rels = []
    for f in F.frel:
        t = f['target']
        if f['affine']:
            terms = [(x, float(f['coef'][x])) for x in f['uargs']]
            expr = f"{sym(t)} = " + ' + '.join(f"{g17(c)}*{sym(x)}" for x, c in terms) + f" + {g17(f['off'])}"
        else:
            expr = f"{sym(t)} = {str(f['sym']).replace('**', '^')}"
        for i, x in enumerate(f['uargs']):
            r = dict(id=f'CR{len(rels)+1}', from_element_id=sym(x), to_element_id=sym(t),
                     operator='affine' if f['affine'] else 'nonlinear', expression=expr,
                     description=f"binding {t} = {f['expr']}", upr_type='parametric',
                     consistency_check_result=dict(is_consistent=True, method='parameter_binding',
                                                   witness='', margin=0.0, note=f['expr']))
            if f['affine']:
                r['affine_coeff'] = float(f['coef'][x])
                r['affine_offset'] = float(f['off']) if i == 0 else 0.0
                r['upr_sigma'] = f"sigma({x}) = {g17(f['coef'][x])}*{x} affine"
            else:
                r['operator_note'] = 'nonlinear:taylor_enclosure; operators=' + ','.join(f['ops'])
                r['upr_sigma'] = 'nonlinear binding; Taylor enclosure required'
            rels.append(r)
    unfilled = [
        'derived elements: native half-width not set (G empty); propagation must supply the arrival. Predicted linear arrival is stored in expected_linear_arriving_half_width for validation only.',
        'record-valued bindings (component.material=material, medium=...) omitted: record internals are not exposed by the package.',
        'connect() relations omitted (acausal; out of scope).',
        'nonlinear relations carry no affine_coeff/affine_offset; the propagator must Taylor-enclose from the expression.',
        'fixed (interval-free) parameters are folded to nominal constants inside expressions and are not elements.',
    ]
    folded_edges = sum(len(b['args']) for b in F.rels) - sum(len(f['uargs']) for f in F.frel)
    return dict(
        scenario_id=f'msl_{name}', name=name,
        description=f'MSL parameter-binding layer of {name} (ICSA package v0.1); intervals from the overlay.',
        nl_description='', models=list(models.values()), consistency_relations=rels,
        provenance=dict(created_by='msl_to_mmscore.py', library='MSL 4.2.0 dev', library_commit=PIN,
                        core_only=core_only, hypothetical_eps=hyp, unfilled_fields=unfilled,
                        n_elements=len(elems), n_relations=len(rels),
                        n_fixed_edges_folded=folded_edges))


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('systems', nargs='*')
    ap.add_argument('--all-bindings', action='store_true')
    ap.add_argument('--hypothetical', type=float, default=None)
    ap.add_argument('--out', default=os.path.join(HERE, 'scenarios_json'))
    A = ap.parse_args()
    os.makedirs(A.out, exist_ok=True)
    for n in (A.systems or SYSTEMS):
        d = convert(n, not A.all_bindings, A.hypothetical)
        tag = ('_allbind' if A.all_bindings else '') + (f'_hyp{A.hypothetical:g}' if A.hypothetical else '')
        p = os.path.join(A.out, f'{n}{tag}_mms.json')
        json.dump([d], open(p, 'w'), indent=1)
        print(os.path.basename(p), 'elements', d['provenance']['n_elements'],
              'relations', d['provenance']['n_relations'])
