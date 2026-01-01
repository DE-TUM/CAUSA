"""G3 variant B: classify the 16 not-detected mutants as real miss or equivalent mutant (user, 2026-10-22).

Equivalent mutant: the base rule is vacuous at baseline (r_e = 0 for every admissible state, so the rule constrains
nothing), the injected rule (M3: the same magnitude rule with 2 eps; M7: an exact copy) is then vacuous too, and the
mutated set imposes exactly the baseline's (empty) constraint: no new contradiction, no MUS, and the audit reports
every rule of the group vacuous. Real miss: anything else (a MUS, a contradiction, an injected rule reported
irredundant, a rule outside the group changed, an abstention).
Also lists the 8 vacuous authored rules with their bound, D_e and why no uncertainty reaches the element in B.
Writes <g3>/classification.csv. usage: python -I g3_classify.py <worktree>"""
import csv
import json
import os
import sys

W = sys.argv[1]
G = os.path.join(W, 'subjects', 'aadl', 'gates', 'G3')
rd = lambda p: list(csv.DictReader(l for l in open(p, encoding='utf-8') if not l.startswith('#')))  # noqa: E731
score = [r for r in rd(os.path.join(G, 'score.csv')) if r['detected'] == '0']
base = {(r['scenario'], r['rule_id']): r for r in rd(os.path.join(G, 'base.csv'))}
mut = {}
for r in rd(os.path.join(G, 'mutants.csv')):
    mut.setdefault(r['scenario'], {})[r['rule_id']] = r
out = []
for s in score:
    m = json.load(open(os.path.join(G, s['file']), encoding='utf-8'))
    md = m['mutation']
    dom, tgt, inj = md['domain'], md['target_rule'], md['injected']
    b = base[(dom, tgt)]
    g = mut[s['file']]
    grp = [r for r in g.values() if r['group'] == md['base']]
    others_changed = [rid for rid, r in g.items() if rid not in inj and (dom, rid) in base
                      and r['decision'] != base[(dom, rid)]['decision']]
    cond = dict(base_vacuous=b['decision'] == 'vacuous',
                injected_vacuous=all(g[i]['decision'] == 'vacuous' for i in inj),
                group_all_vacuous=all(r['decision'] == 'vacuous' for r in grp),
                no_mus=not any(r['minimal_unsat_subsets'] for r in g.values()),
                no_contradiction=not any(r['decision'] in ('contradiction', 'undecided') for r in g.values()),
                no_other_change=not others_changed)
    eq = all(cond.values())
    out.append([s['file'], md['op'], dom, tgt, 'equivalent mutant' if eq else 'real miss',
                '; '.join('%s=%s' % kv for kv in cond.items()),
                'base rule vacuous at baseline: the injected %s rule is vacuous too and the set constrains nothing, '
                'before and after' % ('weaker (2 eps)' if md['op'] == 'M3' else 'duplicate') if eq else s['missed_items']])
with open(os.path.join(G, 'classification.csv'), 'w', encoding='utf-8', newline='') as f:
    w = csv.writer(f, lineterminator='\n')
    w.writerow(['file', 'op', 'input', 'target_rule', 'class', 'conditions', 'reason'])
    w.writerows(out)
n_eq = sum(r[4] == 'equivalent mutant' for r in out)
print('not detected %d: equivalent mutants %d, real misses %d' % (len(out), n_eq, len(out) - n_eq))
for r in out:
    if r[4] != 'equivalent mutant':
        print('  REAL MISS', r[0], r[5])

# the 8 vacuous authored rules in B
E = rd(os.path.join(W, 'subjects', 'aadl', 'expected.csv'))
vac = sorted({(sc, rid) for (sc, rid), r in base.items() if r['decision'] == 'vacuous'})
print('\nvacuous authored rules at baseline (B): %d' % len(vac))
for sc, rid in vac:
    e = [x for x in E if x['rule'] == rid]
    a = [x for x in E if x['variant'] == 'A' and x['rule'] == rid.replace('_b/', '/').replace('/mag_b', '/mag')]
    x = e[0] if e else {}
    xa = a[0] if a else {}
    print('  %s | eps %s | B: D_e [%s, %s], r_e %s | A: r_e %s, sources %s' % (
        rid, x.get('bound'), x.get('lo'), x.get('hi'), x.get('r_e'), xa.get('r_e'), xa.get('shares', '')[:110]))
