"""Fixtures for additional determining relations (reviewer follow-up, 2026-10-22): an element v with two determining
relations, v = s1 + s2 and v = s3, so CAUSA intersects the two derivations and Xi_e carries one joint-equation row
(g_v^R1 - g_v^R2) xi = c_v^R2 - c_v^R1 on the blocks of s1, s2, s3. The scoped element is e = v + s4.
  MD_A: centres agree (c3 = c1 + c2): the row's rhs is 0.
  MD_B: centres differ (c3 = c1 + c2 + 1): rhs != 0.
Revisions (cases.json): A1 s4 at 0.5 (row untouched), A2 s1, s2, s3 at a common 0.5 (rhs 0), B1 s1 alone at 0.5 (no common
factor), B2 s1, s2, s3 at 0.5 on MD_B (rhs != 0). Corpus schema as in the scaling generator.
usage: python -I make_fixtures.py <out dir>"""
import json
import os
import sys

OUT = sys.argv[1]


def band(c, hw):
    return dict(type='interval', min=c - hw, max=c + hw, source='fixture',
                zonotope=dict(type='constrained_zonotope', center=c, G=[hw], A=[[0]], b=[0]))


def derived(lo, hi):
    return dict(type='derived', min=lo, max=hi, source='fixture: forward interval',
                zonotope=dict(type='constrained_zonotope', center=(lo + hi) / 2, G=[(hi - lo) / 2], A=[], b=[]))


def el(sym, model, u, cat):
    return dict(id='e_' + sym, symbol=sym, name=sym, unit='-', model_id=model, uncertainty=u,
                classification=dict(uncertainty_category=cat))


def rel(rid, fr, to, expr):
    return dict(id=rid, from_element_id='e_' + fr, to_element_id='e_' + to, operator='parametric', expression=expr,
                upr_type='parametric')


def scenario(sid, c3, note):
    s = {'s1': (4.0, 1.0), 's2': (6.0, 1.0), 's3': (c3, 2.0), 's4': (5.0, 1.0)}
    lo1, hi1 = 8.0, 12.0                                   # R1: s1 + s2
    lo2, hi2 = c3 - 2.0, c3 + 2.0                          # R2: s3
    vlo, vhi = max(lo1, lo2), min(hi1, hi2)
    models = [dict(id='M0', name='Sources', elements=[el(k, 'M0', band(*v), 'root') for k, v in s.items()]),
              dict(id='M1', name='Derived', elements=[el('v', 'M1', derived(vlo, vhi), 'derived')]),
              dict(id='M2', name='Target', elements=[el('e', 'M2', derived(vlo + 4.0, vhi + 6.0), 'derived')])]
    rels = [rel('R1a', 's1', 'v', 'v = s1 + s2'), rel('R1b', 's2', 'v', 'v = s1 + s2'), rel('R2', 's3', 'v', 'v = s3'),
            rel('R3a', 'v', 'e', 'e = v + s4'), rel('R3b', 's4', 'e', 'e = v + s4')]
    return [dict(scenario_id=sid, name=sid, description=note, models=models, consistency_relations=rels)]


os.makedirs(OUT, exist_ok=True)
json.dump(scenario('MD_A', 10.0, 'v has two determining relations (v = s1 + s2, v = s3); centres agree, joint row rhs 0'),
          open(os.path.join(OUT, 'MD_A.json'), 'w'), indent=1)
json.dump(scenario('MD_B', 11.0, 'v has two determining relations (v = s1 + s2, v = s3); centres differ by 1, joint row rhs != 0'),
          open(os.path.join(OUT, 'MD_B.json'), 'w'), indent=1)
cases = [dict(id='A1', file='MD_A.json', sid='MD_A', k={'s4': 0.5}, expect='pass (row untouched)'),
         dict(id='A2', file='MD_A.json', sid='MD_A', k={'s1': 0.5, 's2': 0.5, 's3': 0.5}, expect='pass (common factor, rhs 0)'),
         dict(id='B1', file='MD_A.json', sid='MD_A', k={'s1': 0.5}, expect='fail (no common factor)'),
         dict(id='B2', file='MD_B.json', sid='MD_B', k={'s1': 0.5, 's2': 0.5, 's3': 0.5}, expect='fail (rhs != 0)')]
json.dump(cases, open(os.path.join(OUT, 'cases.json'), 'w'), indent=1)
print('wrote MD_A.json, MD_B.json, cases.json')
