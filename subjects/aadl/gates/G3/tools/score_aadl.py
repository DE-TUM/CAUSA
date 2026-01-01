"""AADL gate G3: score the mutant run with the RQ1 criteria (eval/rq1_audit/mutants/score_mutants.py, main loop copied
without change of logic; only the inputs differ: OUTDIR/index.csv, OUTDIR/mutants.csv, baseline OUTDIR/base.csv).
Also the clean controls: every clean input (base.csv) must report no contradiction, no MUS and no equivalence class
(the corpus-level 'no defect where none was injected' check) -- reported separately.
Writes OUTDIR/score.csv and OUTDIR/score_table.txt. usage: python -I score_aadl.py <worktree> <outdir>"""
import csv
import importlib.util
import json
import os
import sys
from collections import defaultdict

WT, OUT = sys.argv[1], sys.argv[2]
spec = importlib.util.spec_from_file_location('sm', os.path.join(WT, 'eval', 'rq1_audit', 'mutants', 'score_mutants.py'))
sm = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sm)
parse_sets = sm.parse_sets


def rows(p):
    with open(p, encoding='utf-8') as f:
        return list(csv.DictReader(l for l in f if not l.startswith('#')))


BASE = {(r['scenario'], r['rule_id']): r for r in rows(os.path.join(OUT, 'base.csv'))}


def base_decision(mut, rid):
    r = BASE.get((mut['mutation']['domain'], rid))
    return r['decision'] if r else None


got = defaultdict(dict)
for r in rows(os.path.join(OUT, 'mutants.csv')):
    got[r['scenario']][r['rule_id']] = r
idx = rows(os.path.join(OUT, 'index.csv'))
out, table = [], defaultdict(lambda: defaultdict(int))
for m in idx:
    mut = json.load(open(os.path.join(OUT, m['file']), encoding='utf-8'))
    md, exp = mut['mutation'], mut['expected']
    g = got[m['file']]
    injected = set(md['injected'])
    named = set(injected)
    miss, false, undecided = [], [], []
    if set(g) != set(exp['rules']):
        false.append(f'rule set differs: {sorted(set(g) ^ set(exp["rules"]))}')
    b = md['base']
    mus_exp = {frozenset(s) for s in exp['mutant_group']['mus']}
    eq_exp = {frozenset(s) for s in exp['mutant_group']['equivalence_classes_with_injected']}
    for s in mus_exp:
        named |= s
    mus_got, eq_got, other_mus, other_eq = set(), set(), [], []
    for rid, r in g.items():
        if r['group'] == b:
            mus_got |= parse_sets(r['minimal_unsat_subsets'])
        elif r['minimal_unsat_subsets']:
            other_mus.append(rid)
        for c in parse_sets(r['equivalence_class']):
            if c & injected:
                eq_got.add(c)
            else:
                other_eq.append(f'{rid}:{sorted(c)}')
    for rid, e in exp['rules'].items():
        r = g.get(rid)
        if r is None:
            continue
        ok = (r['status'] == e['status'] and r['decision'] == e['decision'])
        in_row = rid in named or e['decision'] != base_decision(mut, rid)
        if not ok:
            item = f'{rid}: expected {e["status"]}/{e["decision"]}, got {r["status"]}/{r["decision"]}'
            if r['decision'] == 'undecided':
                undecided.append(item)
                if in_row:
                    miss.append(item)
            else:
                (miss if in_row else false).append(item)
    if md['control']:
        contra = any(r['decision'] == 'contradiction' for r in g.values())
        detected = not contra and not miss
    else:
        if mus_got != mus_exp:
            miss.append(f'MUS expected {sorted(map(sorted, mus_exp))}, got {sorted(map(sorted, mus_got))}')
        if eq_got != eq_exp:
            miss.append(f'eq expected {sorted(map(sorted, eq_exp))}, got {sorted(map(sorted, eq_got))}')
        detected = not miss
    if md['control'] and mus_got:
        false.append(f'MUS in control: {sorted(map(sorted, mus_got))}')
    if other_mus:
        false.append(f'MUS outside the mutant group: {other_mus}')
    if other_eq:
        false.append(f'equivalence without an injected rule: {other_eq}')
    key = (m['variant'], m['op'], 'control' if md['control'] else 'defect')
    t = table[key]
    t['mutants'] += 1; t['detected'] += int(detected); t['false'] += int(bool(false)); t['undecided'] += len(undecided)
    out.append([m['file'], m['variant'], m['op'], md['class'], int(md['control']), int(detected), int(bool(false)),
                len(undecided), ' | '.join(miss), ' | '.join(false), ' | '.join(undecided)])
with open(os.path.join(OUT, 'score.csv'), 'w', encoding='utf-8', newline='') as f:
    w = csv.writer(f, lineterminator='\n')
    w.writerow(['file', 'variant', 'op', 'class', 'control', 'detected', 'false_report', 'undecided', 'missed_items',
                'false_items', 'undecided_items'])
    w.writerows(out)
# clean inputs: no defect reported where none was injected
clean = defaultdict(lambda: [0, 0, 0, 0])            # rules, contradiction/MUS, undecided, other decisions != irredundant
for (scen, rid), r in BASE.items():
    v = 'B' if scen.endswith('_b') else 'A'
    clean[v][0] += 1
    clean[v][1] += int(r['decision'] == 'contradiction' or bool(r['minimal_unsat_subsets']))
    clean[v][2] += int(r['decision'] == 'undecided')
    clean[v][3] += int(r['decision'] not in ('irredundant', 'contradiction', 'undecided'))
lines = ['variant op  kind     mutants detected not_det false undec']
for k in sorted(table):
    t = table[k]
    lines.append(f'{k[0]:7} {k[1]:3} {k[2]:8} {t["mutants"]:7d} {t["detected"]:8d} {t["mutants"] - t["detected"]:7d} '
                 f'{t["false"]:5d} {t["undecided"]:5d}')
for v in sorted(clean):
    lines.append(f'clean inputs, variant {v}: rules {clean[v][0]}; contradiction {clean[v][1]}, undecided {clean[v][2]}, '
                 f'redundant/equivalent/vacuous (findings, not failures) {clean[v][3]}')
open(os.path.join(OUT, 'score_table.txt'), 'w', encoding='utf-8', newline='\n').write('\n'.join(lines) + '\n')
print('\n'.join(lines))
