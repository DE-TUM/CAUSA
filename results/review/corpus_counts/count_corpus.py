import json, os, sys, collections
ROOT = sys.argv[1]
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
tot = collections.Counter()
distinct_el = set(); distinct_sym = set()
rows = []
for dom, f in FILES.items():
    d = json.load(open(f, encoding='utf-8'))
    scs = d if isinstance(d, list) else [d]
    for s in scs:
        els = [e for m in s['models'] for e in m['elements']]
        idmap = {e['id']: e for e in els}
        rels = s['consistency_relations']
        rule = [r for r in rels if r['operator'] in ('<=', '>=', '<', '>')]
        phys = [r for r in rels if r not in rule]
        # equations: same target + same expression text
        eqs = set((r['to_element_id'], r.get('expression')) for r in phys)
        ops = collections.Counter(r['operator'] for r in rels)
        def val(e):
            u = e.get('uncertainty')
            return json.dumps([e.get('fixed_value'), (u or {}).get('min'), (u or {}).get('max')])
        for e in els:
            distinct_el.add((dom, e['symbol'], val(e)))
            distinct_sym.add((dom, e['symbol']))
        r = dict(dom=dom, scen=len(scs), models=len(s['models']), elements=len(els),
                 distinct_sym=len(set(e['symbol'] for e in els)),
                 rels=len(rels), rule_edges=len(rule), phys_slots=len(phys), equations=len(eqs),
                 ops=dict(ops))
        rows.append(r)
        for k in ('models', 'elements', 'rels', 'rule_edges', 'phys_slots', 'equations'):
            tot[k] += r[k]
for r in rows: print(r)
print(dict(tot))
print('distinct (dom,symbol,value):', len(distinct_el), ' distinct (dom,symbol):', len(distinct_sym))
