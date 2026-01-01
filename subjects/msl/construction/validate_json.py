"""Static checks mirroring what load_mms_scenario.m and equation_key.m need.
Python only. Usage: python validate_json.py scenarios_json/*.json"""
import json, re, sys
import sympy as sp


def lin(expr):
    lhs, rhs = expr.split('=')
    names = set(re.findall(r'[A-Za-z_]\w*', rhs))
    e = sp.sympify(rhs.replace('^', '**'), locals={n: sp.Symbol(n) for n in names})   # I, E, N, S are symbols here, not constants
    return lhs.strip(), e


def check(path):
    d = json.load(open(path))[0]
    errs, ids, syms = [], set(), set()
    for m in d['models']:
        for e in m['elements']:
            if e['id'] in ids: errs.append('dup id ' + e['id'])
            ids.add(e['id'])
            if e['symbol'] in syms: errs.append('dup symbol ' + e['symbol'])
            syms.add(e['symbol'])
            if not re.fullmatch(r'[A-Za-z_]\w*', e['symbol']): errs.append('bad symbol ' + e['symbol'])
            z = e['uncertainty']['zonotope']
            if not isinstance(z['center'], (int, float)) or len(z['G']) > 1: errs.append('non-scalar ' + e['id'])
    rid, groups = set(), {}
    for r in d['consistency_relations']:
        if r['id'] in rid: errs.append('dup rel id')
        rid.add(r['id'])
        if r['from_element_id'] not in ids or r['to_element_id'] not in ids: errs.append('dangling ' + r['id'])
        if r['operator'] == 'affine':
            groups.setdefault((r['to_element_id'], r['expression']), []).append(r)
    n_eq = 0
    for (t, expr), rs in groups.items():
        lhs, e = lin(expr)
        if lhs != t: errs.append('lhs mismatch ' + expr)
        cs = {str(x): float(e.coeff(x)) for x in e.free_symbols}
        for t_ in re.findall(r'[A-Za-z_]\w*', expr.split('=')[1]):
            cs.setdefault(t_, 0.0)      # zero-coefficient (structural) terms survive in the text
        for r in rs:
            if abs(cs[r['from_element_id']] - r['affine_coeff']) > 1e-12 * max(1, abs(r['affine_coeff'])):
                errs.append('coef mismatch ' + r['id'])
        if {r['from_element_id'] for r in rs} != set(cs): errs.append('slot set mismatch ' + t)
        offs = [r['affine_offset'] for r in rs]
        c0 = float(e.subs({x: 0 for x in e.free_symbols}))
        if abs(sum(offs) - c0) > 1e-12 * max(1, abs(c0)): errs.append('offset mismatch ' + t)
        n_eq += 1
    return d['name'], len(ids), len(d['consistency_relations']), n_eq, errs


if __name__ == '__main__':
    bad = 0
    for p in sys.argv[1:]:
        n, ne, nr, nq, errs = check(p)
        print(f'{p.split("/")[-1]:45s} elements {ne:3d} relations {nr:3d} affine-equations {nq:3d} errors {len(errs)}')
        for x in errs[:5]: print('   ', x)
        bad += len(errs)
    sys.exit(1 if bad else 0)
