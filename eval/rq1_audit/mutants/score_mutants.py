"""Score the mutant runs against the pre-registered expectations.

Reads audit/mutants/index.csv, every mutant's 'expected' block, and
audit/out/mutants_<reading>.csv. Writes audit/out/mutants_score.csv (one row
per mutant) and prints the per-operator table
(audit/PREREGISTRATION_MUTATION.md, "Detection and false reports").

detected      : every item of the operator's row is reported exactly. These
                are the decisions the row names, the mutant group's MUS set,
                and the equivalence classes containing an injected rule. A
                control is detected iff no contradiction is reported.
false report  : a reported DEFECT outside the full expected set (A4's
                definition, binding by amendment A5): a decision or label that
                differs from the expectation, a MUS or an equivalence class in
                another group, or an equivalence class not containing an
                injected rule.
undecided     : an abstention (P-A2: neither direction certified), never a
                false report (A5). It is counted in its own column. On a rule
                the operator's row names, it also means not detected (a miss).
"""
import csv, json, os, sys
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
AUDIT = HERE   # CAUSA: the mutant set lives in eval/rq1_audit/mutants/mutants


def parse_sets(txt):
    out = set()
    for part in filter(None, txt.split(';')):
        out.add(frozenset(part.strip().strip('{}').split()))
    return out


RUN = os.path.join(AUDIT, '..', '..', '..', 'results', 'rq1_audit', 'rerun', 'audit_corpus')          # audit-v21: --run DIR (the run's output directory)


def main():
    global RUN
    import argparse, provenance
    ap = argparse.ArgumentParser()
    ap.add_argument('--run', default=RUN, help='directory holding mutants_<reading>.csv and v2_<reading>.csv')
    RUN = os.path.abspath(ap.parse_args().run)
    rel = lambda p: os.path.relpath(p, provenance.ROOT).replace('\\', '/')
    stamp = provenance.stamp_line(__file__, ['audit/mutants/index.csv']
                                  + [rel(os.path.join(RUN, f'{k}_{r}.csv')) for k in ('mutants', 'v2') for r in ('arr', 'ret')])
    idx = provenance.rows(os.path.join(AUDIT, 'mutants', 'index.csv'))
    got = defaultdict(dict)
    for reading in ('arr', 'ret'):
        p = os.path.join(RUN, f'mutants_{reading}.csv')
        for r in provenance.rows(p):
            got[r['scenario']][r['rule_id']] = r
    rows, table = [], defaultdict(lambda: defaultdict(int))
    for m in idx:
        mut = json.load(open(os.path.join(AUDIT, m['file'])))
        mut.pop('provenance', None)
        md, exp = mut['mutation'], mut['expected']
        g = got[m['file']]
        injected = set(md['injected'])
        # rules named by the operator's row: injected, those in an expected MUS,
        # and originals whose expected decision differs from the baseline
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
        # operator-row items
        for rid, e in exp['rules'].items():
            r = g.get(rid)
            if r is None:
                continue
            ok = (r['status'] == e['status'] and r['decision'] == e['decision'])
            in_row = rid in named or e['decision'] != base_decision(mut, rid)
            if not ok:
                item = f'{rid}: expected {e["status"]}/{e["decision"]}, got {r["status"]}/{r["decision"]}'
                if r['decision'] == 'undecided':          # abstention (A5)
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
        near = [rid for rid, r in g.items() if r['near_boundary'] == '1']
        key = (m['reading'], m['op'], 'control' if md['control'] else 'defect')
        t = table[key]
        t['mutants'] += 1; t['detected'] += int(detected); t['false'] += int(bool(false))
        t['near'] += int(bool(near)); t['undecided'] += len(undecided)
        if not md['control']:
            t['steps_closure'] += int(md['steps_closure']); t['steps_full'] += int(md['steps_full'])
        rows.append([m['file'], m['reading'], m['op'], md['class'], int(md['control']),
                     int(detected), int(bool(false)), len(undecided), ' | '.join(miss), ' | '.join(false),
                     ' | '.join(undecided), ';'.join(near), md['steps_closure'] or '', md['steps_full'] or ''])
    with open(os.path.join(RUN, 'mutants_score.csv'), 'w', newline='') as f:
        f.write(stamp + '\n')
        w = csv.writer(f, lineterminator='\n')
        w.writerow(['file', 'reading', 'op', 'class', 'control', 'detected', 'false_report', 'undecided',
                    'missed_items', 'false_items', 'undecided_items', 'near_boundary_rules',
                    'steps_closure', 'steps_full'])
        w.writerows(rows)
    lines = [f'{"reading":7} {"op":3} {"kind":8} {"mutants":>7} {"detected":>8} {"not_det":>7} '
             f'{"false":>5} {"undec":>5} {"near":>4} {"steps_closure":>13} {"steps_full":>10}']
    for k in sorted(table):
        t = table[k]
        lines.append(f'{k[0]:7} {k[1]:3} {k[2]:8} {t["mutants"]:7d} {t["detected"]:8d} '
                     f'{t["mutants"] - t["detected"]:7d} {t["false"]:5d} {t["undecided"]:5d} {t["near"]:4d} '
                     f'{t["steps_closure"]:13d} {t["steps_full"]:10d}')
    print('\n'.join(lines))
    with open(os.path.join(RUN, 'mutants_score_table.txt'), 'w', newline='\n') as f:
        f.write(stamp + '\n' + '\n'.join(lines) + '\n')


_BASE = {}


def base_decision(mut, rid):
    """Baseline decision of an original rule (None for injected rules)."""
    reading = mut['mutation']['reading']
    if reading not in _BASE:
        _BASE[reading] = {(r['scenario'], r['rule_id']): r['decision'] for r in
                          __import__('provenance').rows(os.path.join(RUN, f'v2_{reading}.csv'))}
    return _BASE[reading].get((mut['mutation']['domain'], rid))


if __name__ == '__main__':
    sys.exit(main())
