"""Convert the v2 corpus and its declared rules into rule-audit inputs.

Writes audit/inputs/v2_<reading>/<domain>.json in the fixture schema
(audit/fixtures/README.md), once with every mag/nondeg atom read as arr and
once as ret. src atoms have no reading and are the same in both. The corpus
is read, never edited. convert_scenario() also serves the converter fixtures
(audit/tools/converter_fixtures/, test_converter.py).

Conversion, as written in the corpus:
- element name = symbol; band = the element declares an uncertainty set
  (interval or zonotope); value = fixed_value.
- a ROOT (target of no physical relation) whose declared set has zero width
  (e.g. CoCoME RT_max) is a fixed value: band false, value = its centre. It is
  therefore not a source.
- operator <= / >= : rule edge, bounded = from_element, bound = to_element.
- every other relation is physical. Binary relations with the same target and
  the same expression text are one equation (the corpus splits an equation
  into one relation per argument slot, SEMANTICS 6). An input's coefficient is
  its declared affine_coeff (the spec, build_relation_dispatch.m:702). Where
  none is declared, the expression text is read as an affine form, including
  implicit coefficients +-1.
  - If the text does not mention an input, the gain is UNKNOWN: form
    'unknown_gain' (no mapping through it, edges kept for reachability, no
    a(s) = 0 and no a(lambda) = 0 inferred from it). Only these equations get
    the corpus-issue note.
  - If every input is mentioned but the text is not affine (products,
    quotients, functions, powers of an input), the form is 'nonlinear' (no
    mapping, a(lambda) free) and there is no note.
  An unknown may only drop facts, never add them.
- rules: experiments/declared_rules.m rules_table (33 rules, v2), transcribed
  below; the compound kind is mag(eps) AND nondeg.
"""
import json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, '..', '..'))
D = os.path.join(ROOT, 'subjects', 'corpus', 'data', 'CPS-MMS-dataset')
FILES = {
    'automotive': os.path.join(D, 'ev_powertrain_mms.json'),
    'railway': os.path.join(D, 'railway_etcs_braking_mms.json'),
    'medical': os.path.join(D, 'icu_hemodynamics_mms.json'),
    'satellite': os.path.join(D, 'cubesat_power_budget_mms.json'),
    'building_hvac': os.path.join(D, 'office_thermal_balance_mms.json'),
    'robot_welding': os.path.join(D, 'robot_welding_cell_mms.json'),
    'wind_turbine': os.path.join(D, 'wind_turbine_fatigue_mms.json'),
    'smart_grid': os.path.join(D, 'grid_frequency_response_mms.json'),
    'water_process': os.path.join(D, 'water_dosing_thermal_mms.json'),
    'deltaiot': os.path.join(ROOT, 'subjects', 'corpus', 'data', 'DeltaIOT-data', 'deltaiot_mms.json'),
    'brake_caliper': os.path.join(D, 'brake_caliper_clearance_mms.json'),
}

# (domain, id, part, kind, eps)  kind: mag | cmp | src (eps: [(source, eps)])
RULES = [
    ('automotive', 'R-AUTO-1', 'T_motor_max', 'mag', 20),
    ('automotive', 'R-AUTO-2', 'P_min', 'cmp', 6),
    ('automotive', 'R-AUTO-3', 'K_min', 'src', [('P_motor', 1.5), ('T_batt', 3)]),
    ('railway', 'R-RAIL-1', 'd_brake_max', 'mag', 200),
    ('railway', 'R-RAIL-2', 'cant_max', 'cmp', 20),
    ('railway', 'R-RAIL-3', 'd_brake_max', 'src', [('delta_cant', 50), ('f_contam', 150)]),
    ('medical', 'R-MED-1', 'P_max', 'mag', 15),
    ('medical', 'R-MED-2', 'CO_min', 'cmp', 1.0),
    ('medical', 'R-MED-3', 'C_max', 'src', [('P_sys', 20), ('P_dia', 20)]),
    ('satellite', 'R-SAT-1', 'SOC_min', 'mag', 8),
    ('satellite', 'R-SAT-2', 'mem_max', 'cmp', 64),
    ('satellite', 'R-SAT-3', 'f_min', 'src', [('P_solar', 5), ('theta_err', 2)]),
    ('building_hvac', 'R-HVAC-1', 'T_max', 'mag', 2.0),
    ('building_hvac', 'R-HVAC-2', 'U_max', 'cmp', 0.05),
    ('building_hvac', 'R-HVAC-3', 'T_max', 'src', [('C_CO2', 1.0), ('T_room', 2.0)]),
    ('robot_welding', 'R-ROB-1', 'tol_r', 'mag', 0.5),
    ('robot_welding', 'R-ROB-2', 'm_max', 'cmp', 0.3),
    ('robot_welding', 'R-ROB-3', 'tol_r', 'src', [('tau_1', 0.2), ('err_y', 0.5)]),
    ('wind_turbine', 'R-WIND-1', 'P_elec_min', 'mag', 2000),
    ('wind_turbine', 'R-WIND-2', 'u_max', 'cmp', 0.25),
    ('wind_turbine', 'R-WIND-3', 'N_min', 'src', [('v_hub', 10), ('M_blade', 5)]),
    ('smart_grid', 'R-GRID-1', 'f_min', 'mag', 0.2),
    ('smart_grid', 'R-GRID-2', 'S_max', 'cmp', 10),
    ('smart_grid', 'R-GRID-3', 'P_min', 'src', [('P_bess', 2), ('V_bus', 5)]),
    ('water_process', 'R-WATER-1', 'pH_max', 'mag', 0.3),
    ('water_process', 'R-WATER-2', 'Cl_max', 'cmp', 0.5),
    ('water_process', 'R-WATER-3', 'T_max', 'src', [('FIT101', 5), ('XMEAS21', 10)]),
    ('deltaiot', 'R-IOT-1', 'SNR_m4_gw', 'mag', 0.3),
    ('deltaiot', 'R-IOT-2', 'SNR_m4_gw', 'cmp', 1.0),
    ('deltaiot', 'R-IOT-3', 'SNR_m4_gw', 'src', [('SNR_m13_m11', 0.2), ('SNR_m3_gw', 0.5)]),
    ('brake_caliper', 'R-BRAKE-1', 'c_max', 'mag', 2.0),
    ('brake_caliper', 'R-BRAKE-2', 'c_max', 'cmp', 4.0),
    ('brake_caliper', 'R-BRAKE-3', 'c_max', 'src', [('d_disc', 1.5)]),
]

# Known corpus issue, reported separately (decisions of 2026-09-30); unknown gains only.
ISSUE = 'affected by known corpus issue (tracker step 11, DeltaIoT A7)'

RULE_OPS = {'<=', '>='}


def load(dom):
    d = json.load(open(FILES[dom]))
    return d[0] if isinstance(d, list) else d


# ---------------------------------------------------------------- expressions
TOKEN = re.compile(r'\s*(?:(\d+\.?\d*(?:[eE][-+]?\d+)?|\.\d+(?:[eE][-+]?\d+)?)'
                   r'|([A-Za-z_][\w.]*)|(\*\*|[-+*/^()]))')


class NotAffine(Exception):
    pass


def _tokens(txt):
    txt = txt.strip()
    pos, out = 0, []
    while pos < len(txt):
        m = TOKEN.match(txt, pos)
        if not m or m.end() == pos:
            raise NotAffine('token at ' + txt[pos:])
        num, ident, op = m.groups()
        if num is not None:
            out.append(('n', float(num)))
        elif ident is not None:
            out.append(('i', ident))
        else:
            out.append(('o', '^' if op == '**' else op))
        pos = m.end()
    return out


def parse_affine(rhs):
    """Read rhs as an affine form {identifier: coefficient, '': constant}.
    Raises NotAffine for products or quotients of identifiers, functions, and
    powers involving an identifier."""
    toks = _tokens(rhs)
    pos = [0]

    def peek():
        return toks[pos[0]] if pos[0] < len(toks) else ('end', None)

    def take():
        t = peek()
        pos[0] += 1
        return t

    def is_const(f):
        return all(k == '' for k in f)

    def add(a, b, sign):
        r = dict(a)
        for k, v in b.items():
            r[k] = r.get(k, 0.0) + sign * v
        return r

    def scale(a, c):
        return {k: c * v for k, v in a.items()}

    def expr():
        f = term()
        while peek() in (('o', '+'), ('o', '-')):
            sign = 1.0 if take()[1] == '+' else -1.0
            f = add(f, term(), sign)
        return f

    def term():
        f = unary()
        while peek() in (('o', '*'), ('o', '/')):
            op = take()[1]
            g = unary()
            if op == '*':
                if is_const(f):
                    f = scale(g, f.get('', 0.0))
                elif is_const(g):
                    f = scale(f, g.get('', 0.0))
                else:
                    raise NotAffine('product of inputs')
            else:
                if not is_const(g) or g.get('', 0.0) == 0:
                    raise NotAffine('quotient by an input')
                f = scale(f, 1.0 / g[''])
        return f

    def unary():
        if peek() in (('o', '+'), ('o', '-')):
            sign = -1.0 if take()[1] == '-' else 1.0
            return scale(unary(), sign)
        return power()

    def power():
        f = atom()
        if peek() == ('o', '^'):
            take()
            g = unary()
            if is_const(f) and is_const(g):
                return {'': f.get('', 0.0) ** g.get('', 0.0)}
            raise NotAffine('power of an input')
        return f

    def atom():
        t = take()
        if t[0] == 'n':
            return {'': t[1]}
        if t[0] == 'i':
            if peek() == ('o', '('):
                raise NotAffine('function')
            return {t[1]: 1.0}
        if t == ('o', '('):
            f = expr()
            if take() != ('o', ')'):
                raise NotAffine('parenthesis')
            return f
        raise NotAffine('unexpected ' + str(t))

    f = expr()
    if pos[0] != len(toks):
        raise NotAffine('trailing tokens')
    return f


def mentioned(rhs, tokens):
    return any(re.search(r'(?<![\w.])' + re.escape(t) + r'(?![\w.])', rhs) for t in tokens)


def declared_coeff(r):
    ac = r.get('affine_coeff')
    if isinstance(ac, list) and len(ac) == 1 and isinstance(ac[0], (int, float)):
        return float(ac[0])
    if isinstance(ac, (int, float)):
        return float(ac)
    return None


def equation(group, expr, sym):
    """Form and coefficients of one equation (its binary relations share target and text).
    A declared affine_coeff takes precedence. Otherwise:
      unknown_gain : an input the text does not mention;
      nonlinear    : every such input is mentioned, but the text is not affine;
      affine       : coefficients read from the affine form."""
    rhs = expr.split('=', 1)[1] if '=' in expr else expr
    try:
        form_txt = parse_affine(rhs)
    except NotAffine:
        form_txt = None
    coeffs, unread, unmentioned = [], False, False
    for r in group:
        fid = r['from_element_id']
        c = declared_coeff(r)
        if c is None:
            toks = {fid, sym[fid]}
            if not mentioned(rhs, toks):
                unmentioned = True
            elif form_txt is None:
                unread = True
            else:
                c = sum(form_txt.get(t, 0.0) for t in toks)
        coeffs.append(c)
    if unmentioned:
        return 'unknown_gain', None
    if unread:
        return 'nonlinear', None
    return 'affine', coeffs


def zero_width(u):
    z = u.get('zonotope')
    if isinstance(z, dict) and 'G' in z:
        G = z['G']
        flat = []
        for row in (G if isinstance(G, list) else [G]):
            flat += row if isinstance(row, list) else [row]
        return all(x == 0 for x in flat)
    return u.get('type') == 'interval' and u.get('min') == u.get('max')


def centre(u):
    z = u.get('zonotope')
    if isinstance(z, dict) and isinstance(z.get('center'), (int, float)):
        return float(z['center'])
    return float(u['min'])


# ---------------------------------------------------------------- conversion
def convert_scenario(s, rules_spec, reading, label, source_file=''):
    byid = {}
    for mdl in s['models']:
        for e in mdl['elements']:
            byid[e['id']] = e
    sym = {i: e['symbol'] for i, e in byid.items()}
    assert len(set(sym.values())) == len(sym), (label, 'duplicate symbols')
    phys_targets = {r['to_element_id'] for r in s['consistency_relations']
                    if r['operator'] not in RULE_OPS}

    els = []
    for i, e in byid.items():
        u = e.get('uncertainty') or {}
        band = ('zonotope' in u) or (u.get('type') == 'interval')
        value = e.get('fixed_value')
        if band and i not in phys_targets and zero_width(u):
            band = False                       # zero-width root: a fixed value, not a source
            if value is None:
                value = centre(u)
        els.append({'name': e['symbol'], 'band': bool(band), 'value': value})

    rels, eqs = [], {}
    for r in s['consistency_relations']:
        fr, to = sym[r['from_element_id']], sym[r['to_element_id']]
        if r['operator'] in RULE_OPS:
            rels.append({'id': r['id'], 'kind': 'rule_edge', 'bounded': fr, 'bound': to,
                         'operator': r['operator']})
            continue
        eqs.setdefault((to, r['expression']), []).append(r)
    for (to, expr), group in eqs.items():
        form, coeffs = equation(group, expr, sym)
        rel = {'id': '+'.join(r['id'] for r in group), 'kind': 'physical', 'target': to,
               'inputs': [sym[r['from_element_id']] for r in group], 'form': form}
        if form == 'affine':
            rel['coeffs'] = coeffs
            rel['offset'] = 0
        else:
            rel['expr'] = expr
        if form == 'unknown_gain':
            rel['issue'] = ISSUE
        rels.append(rel)

    rules = []
    for (rid, part, kind, eps) in rules_spec:
        if kind == 'mag':
            phi = {'op': 'mag', 'k': reading, 'eps': eps}
        elif kind == 'cmp':
            phi = {'op': 'and', 'args': [{'op': 'mag', 'k': reading, 'eps': eps},
                                         {'op': 'nondeg', 'k': reading}]}
        else:
            phi = {'op': 'src', 'eps': [{'source': n, 'eps': v} for n, v in eps]}
        rules.append({'id': rid, 'element': part, 'phi': phi})
    return {'id': label, 'source_file': source_file, 'elements': els,
            'relations': rels, 'rules': rules}


def convert(dom, reading):
    spec = [(rid, part, kind, eps) for (d, rid, part, kind, eps) in RULES if d == dom]
    return convert_scenario(load(dom), spec, reading, f'v2_{reading}_{dom}',
                            os.path.relpath(FILES[dom], ROOT).replace('\\', '/'))


def main():
    import provenance                      # audit-v21: stamped inputs (the corpus files are the sources)
    stamp = provenance.stamp_line(__file__, [os.path.relpath(FILES[d], ROOT).replace('\\', '/') for d in FILES])
    n = 0
    for reading in ('arr', 'ret'):
        out = os.path.join(ROOT, 'subjects', 'corpus', 'audit_inputs', f'v2_{reading}')
        os.makedirs(out, exist_ok=True)
        for dom in FILES:
            arch = {'provenance': stamp, **convert(dom, reading)}
            with open(os.path.join(out, dom + '.json'), 'w', newline='\n') as f:
                json.dump(arch, f, indent=1)
            n += len(arch['rules'])
    print('rules written (both readings):', n)


if __name__ == '__main__':
    sys.exit(main())
