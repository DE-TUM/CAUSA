"""Table II under one counting rule (PLAN.md, 2026-10-22): every model, element, relation, source, scoped element and
rule counted once, distinct across scenario files and variants of a subject row; relations one per equation (rule
edges excluded); sources = distinct roots with nonzero width.

Identities (per subject folder / domain, so equal names in different subjects stay distinct):
  model     (subject, model name)
  element   (subject, symbol)                    -- or, second pass, (subject, symbol, value in its scenario)
  equation  (target element, expression text)    -- relations with operator <= / >= are rule edges, excluded
  source    element that is no equation's target in its scenario and has a nonzero-width band
  scoped    element carrying at least one declared rule
  rule      (element, kind, bound)
Declared rules: AADL rules.json (per variant); corpus: approach/audit/v2_to_audit.py RULES (33);
UncertainTree and CoCoME: the rule edges their scenario files declare (bounded element <= bound).
usage: python -I table2_onerule.py <CAUSA worktree with subjects/aadl>"""
import glob
import importlib.util
import json
import os
import sys

R = sys.argv[1]
RULE_OPS = ('<=', '>=')


def scenarios(path):
    d = json.load(open(path, encoding='utf-8'))
    return d if isinstance(d, list) else [d]


def width(u):
    if not u:
        return 0.0
    if u.get('min') is not None and u.get('max') is not None:
        return float(u['max']) - float(u['min'])
    z = u.get('zonotope') or {}
    flat, stack = [], [z.get('G')]
    while stack:
        x = stack.pop()
        if isinstance(x, list):
            stack.extend(x)
        elif isinstance(x, (int, float)):
            flat.append(abs(x))
    return sum(flat)


def value(e):
    u = e.get('uncertainty')
    return (u.get('min'), u.get('max')) if u else (e.get('fixed_value'),)


def count(files_by_subject, rules_by_subject, rule_edges_as_rules, by_value):
    M, E, Q, S, P, Ru = set(), set(), set(), set(), set(), set()
    for subj, files in files_by_subject.items():
        where = {}                                           # (scenario id, symbol) -> element key
        for f in files:
            for sc in scenarios(f):
                els = {e['id']: e for m in sc['models'] for e in m['elements']}

                def key(e):
                    return (subj, e['symbol'], value(e)) if by_value else (subj, e['symbol'])
                for m in sc['models']:
                    M.add((subj, m.get('name') or m['id']))
                for e in els.values():
                    E.add(key(e))
                    where[(sc.get('scenario_id'), e['symbol'])] = key(e)
                targets = set()
                for r in sc['consistency_relations']:
                    to = els[r['to_element_id']]
                    if r['operator'] in RULE_OPS:
                        if rule_edges_as_rules:
                            fr = els[r['from_element_id']]
                            P.add(key(fr))
                            Ru.add((key(fr), r['operator'], key(to)))
                        continue
                    targets.add(r['to_element_id'])
                    Q.add((key(to), r.get('expression') or ''))
                for i, e in els.items():
                    if i not in targets and width(e.get('uncertainty')) > 0:
                        S.add(key(e))
        for scid, el, rk in rules_by_subject.get(subj, []):
            k = where.get((scid, el), (subj, el)) if by_value else (subj, el)
            P.add(k)
            Ru.add((k, rk))
    return dict(models=len(M), elements=len(E), relations=len(Q), sources=len(S), scoped=len(P), rules=len(Ru))


spec = importlib.util.spec_from_file_location('v2a', os.path.join(R, 'approach', 'audit', 'v2_to_audit.py'))
v2a = importlib.util.module_from_spec(spec)
spec.loader.exec_module(v2a)
subs = sorted(d for d in os.listdir(os.path.join(R, 'subjects', 'aadl'))
              if os.path.isdir(os.path.join(R, 'subjects', 'aadl', d)) and d not in ('run', 'display_system', 'gates'))
ut = sorted(glob.glob(os.path.join(R, 'subjects', 'uncertaintree', 'utree_*_mms.json')))
coc = os.path.join(R, 'subjects', 'cocome', 'cocome_mms.json')
coc_aff = os.path.join(R, 'subjects', 'cocome', 'cocome_mms_affine.json')

for byv in (False, True):
    print()
    print('== element identity: %s' % ('(subject, symbol, value)' if byv else '(subject, symbol)'))
    rows = {}
    rows['UncertainTree (15 files)'] = count({'utree': ut}, {}, True, byv)
    rows['CoCoME (cocome_mms.json)'] = count({'cocome': [coc]}, {}, True, byv)
    rows['CoCoME (+ affine variant file)'] = count({'cocome': [coc, coc_aff]}, {}, True, byv)
    rows['corpus v2 (11 domains)'] = count({d: [f] for d, f in v2a.FILES.items()},
                                           {d: [(None, part, (kind, str(eps))) for (dd, rid, part, kind, eps) in v2a.RULES if dd == d]
                                            for d in v2a.FILES}, False, byv)
    for var, suffix in (('A', '_mms.json'), ('B', '_mms_B.json')):
        files, rules = {}, {}
        for s in subs:
            files[s] = [f for f in glob.glob(os.path.join(R, 'subjects', 'aadl', s, '*' + suffix))
                        if var == 'B' or not f.endswith('_mms_B.json')]
            rules[s] = [(g['scenario'], g['element'], (r['kind'], r.get('eps', r.get('limit'))))
                        for g in json.load(open(os.path.join(R, 'subjects', 'aadl', s, 'rules.json'), encoding='utf-8'))
                        if g.get('variant', var) == var for r in g['rules']]
        rows['AADL %s (%d folders)' % (var, len(subs))] = count(files, rules, False, byv)
    print('%-34s %7s %8s %9s %7s %6s %5s' % ('row', 'models', 'elements', 'relations', 'sources', 'scoped', 'rules'))
    for k, v in rows.items():
        print('%-34s %7d %8d %9d %7d %6d %5d' % (k, v['models'], v['elements'], v['relations'], v['sources'], v['scoped'], v['rules']))
print()
print('AADL subject folders:', subs)
