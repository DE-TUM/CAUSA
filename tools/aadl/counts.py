"""Distinct counts of the AADL subjects for Table II (deduplicated across roots and variants).

usage: python -I tools/aadl/counts.py  -> prints a table and writes subjects/aadl/table2_counts.csv

Counting rules = those behind the UncertainTree row of results/tables/t1_subjects.tex (52 / 146 / 82 / 44 / 58),
reproduced by `uncertaintree()` below from subjects/uncertaintree/utree_*_mms.json:
  models     = entries of `models`
  elements   = entries of `models[].elements`
  relations  = entries of `consistency_relations` (one per input slot of an equation, plus rule edges)
  parts      = entries of `provenance.scoped_parts` (the rule element and its bound element)
  sources    = source-instances: elements with an `uncertainty` band (any width) and no equation, counted once
               per scoped part they reach through the physical relations (a bound part reaches through its rule
               edge to the bounded element)
UncertainTree sums these over its 15 scenario files. Here every item is counted once across roots and variants:
an element is identified by (subject, symbol, variant-A value), a model by (subject, view), a relation by
(subject, from element, to element, operator, coefficient), a rule by (subject, element, kind, bound).
"""
import csv
import glob
import json
import os

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))


def graph(s):
    el = {e['id']: e for m in s['models'] for e in m['elements']}
    preds, bounds = {}, {}
    for r in s['consistency_relations']:
        f, t = el[r['from_element_id']]['symbol'], el[r['to_element_id']]['symbol']
        if r['operator'] in ('<=', '>='):
            bounds[t] = f
        else:
            preds.setdefault(t, set()).add(f)
    return el, preds, bounds


def reach(preds, x):
    seen, stack = {x}, [x]
    while stack:
        for p in preds.get(stack.pop(), ()):
            if p not in seen:
                seen.add(p)
                stack.append(p)
    return seen


def part_sources(s):
    el, preds, bounds = graph(s)
    sym = {e['symbol']: e for e in el.values()}
    out = {}
    for p in s['provenance'].get('scoped_parts', []):
        t = bounds.get(p, p)
        out[p] = {x for x in reach(preds, t) if x not in preds and 'uncertainty' in sym[x]}
    return out


def uncertaintree():
    t = dict(models=0, elements=0, relations=0, parts=0, sources=0)
    for f in sorted(glob.glob(os.path.join(ROOT, 'subjects', 'uncertaintree', 'utree_*_mms.json'))):
        d = json.load(open(f))
        for s in (d if isinstance(d, list) else [d]):
            t['models'] += len(s['models'])
            t['elements'] += sum(len(m['elements']) for m in s['models'])
            t['relations'] += len(s['consistency_relations'])
            ps = part_sources(s)
            t['parts'] += len(ps)
            t['sources'] += sum(len(v) for v in ps.values())
    return t


def value(e):
    return (e['uncertainty']['min'], e['uncertainty']['max']) if 'uncertainty' in e else (e['fixed_value'],)


def aadl():
    models, elements, relations, rules, flows, flow_decl = set(), set(), set(), set(), set(), set()
    src = {'A': set(), 'B': set()}
    parts, si = set(), {'A': set(), 'B': set()}
    per_scenario = dict(models=0, elements=0, relations=0, scenarios=0)
    reqs = set()
    for d in sorted(glob.glob(os.path.join(ROOT, 'subjects', 'aadl', '*', ''))):
        subj = os.path.basename(d[:-1])
        fa = os.path.join(d, f'{subj}_mms.json')
        if not os.path.isfile(fa):
            continue
        A = {s['scenario_id']: s for s in json.load(open(fa))}
        B = {s['scenario_id']: s for s in json.load(open(os.path.join(d, f'{subj}_mms_B.json')))}
        if not A:
            continue
        for sid, s in A.items():
            per_scenario['scenarios'] += 1
            per_scenario['models'] += len(s['models'])
            per_scenario['elements'] += sum(len(m['elements']) for m in s['models'])
            per_scenario['relations'] += len(s['consistency_relations'])
            ident = {e['symbol']: (subj, e['symbol'], value(e)) for m in s['models'] for e in m['elements']}
            for v, sc in (('A', s), ('B', B[sid + '_b'])):
                el, preds, bounds = graph(sc)
                for m in sc['models']:
                    if m['elements']:
                        models.add((subj, m['id']))
                    for e in m['elements']:
                        elements.add(ident[e['symbol']])
                        if 'uncertainty' in e and e['symbol'] not in preds:
                            src[v].add(ident[e['symbol']])
                        if e.get('osate', {}).get('method') == 'END_TO_END':
                            flows.add(ident[e['symbol']])
                            flow_decl.add((subj, e['provenance'][0]['file'], e['provenance'][0]['line']))
                for r in sc['consistency_relations']:
                    relations.add((ident[el[r['from_element_id']]['symbol']], ident[el[r['to_element_id']]['symbol']],
                                   r['operator'], r.get('affine_coeff')))
                for p, ss in part_sources(sc).items():
                    parts.add(ident[p])
                    for x in ss:
                        si[v].add((ident[p], ident[x]))
        for rr in json.load(open(os.path.join(d, 'rules.json'))):
            if rr['variant'] != 'A' or not rr.get('rules'):
                continue
            e = A[rr['scenario']]
            ident = {x['symbol']: (subj, x['symbol'], value(x)) for m in e['models'] for x in m['elements']}
            reqs.add((subj, rr['req_file'], rr['req_line'], rr['etef'], rr['rule_type']))
            for r in rr['rules']:
                rules.add((ident[rr['element']], r['kind'], r.get('limit', r.get('eps'))))
    rule_elems = {r[0] for r in rules}
    return dict(models=len(models), elements=len(elements), relations=len(relations),
                equations=len({r[1] for r in relations if r[2] == 'affine'}),
                rule_edges=len({r for r in relations if r[2] in ('<=', '>=')}),
                sources_A=len(src['A']), sources_B=len(src['B']), scoped_parts=len(parts),
                scoped_rule_elements=len(rule_elems), source_instances_A=len(si['A']),
                source_instances_B=len(si['B']), rules=len(rules),
                rules_valhi=sum(1 for r in rules if r[1] == 'limit_hi'),
                rules_mag=sum(1 for r in rules if r[1] == 'mag'),
                authored_requirements=len(reqs),
                authored_requirements_end_to_end=sum(1 for r in reqs if r[4] == 'end_to_end'),
                authored_requirements_budget=sum(1 for r in reqs if r[4] == 'budget'),
                flow_instances=len(flows), flow_declarations=len(flow_decl),
                scenarios=per_scenario['scenarios'], models_summed=per_scenario['models'],
                elements_summed=per_scenario['elements'], relations_summed=per_scenario['relations'])


def main():
    ut = uncertaintree()
    ad = aadl()
    print('UncertainTree check (t1_subjects.tex: 52 / 146 / 82 / 44 / 58):', ut)
    for k, v in ad.items():
        print(f'{k:36s} {v}')
    with open(os.path.join(ROOT, 'subjects', 'aadl', 'table2_counts.csv'), 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f, lineterminator='\n')
        w.writerow(['count', 'value'])
        for k, v in ut.items():
            w.writerow([f'uncertaintree_check_{k}', v])
        for k, v in ad.items():
            w.writerow([k, v])


if __name__ == '__main__':
    main()
