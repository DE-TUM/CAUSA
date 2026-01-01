"""Row-by-row comparison: implementation A (MATLAB, audit/out/) vs B (Python, rule-audit-py).

B's CSVs are extracted read-only into audit/out/compare_py_<commit>/py_*.csv
(git show <commit>:audit/python/results/<name>.csv). Compared per rule, after
normalising set notation (A: '{a b};{c d}', groups 'a,b'; B: 'a+b|c+d',
groups 'a+b'):

  status; reasons (undefined rules); group (set of base elements);
  the group's MUS set; the equivalence class containing the rule;
  fixtures/v2: redundancy (A: 'not_assessed' in a contradictory group, else its
  decision), contradiction flag, corpus_issue;
  mutants: decision.

Writes compare_rows.csv (every compared rule, every differing field) and prints
counts. Labels are compared after normalisation only; a difference in decision
or MUS content is never normalised away.
"""
import csv, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
AUDIT = HERE   # CAUSA: the mutant set lives in eval/rq1_audit/mutants/mutants


def rd(p):
    return list(csv.DictReader(open(p, newline='', encoding='utf-8')))


def a_sets(txt):
    return frozenset(frozenset(p.strip().strip('{}').split()) for p in txt.split(';') if p.strip())


def b_sets(txt):
    return frozenset(frozenset(p.split('+')) for p in txt.split('|') if p.strip())


def a_group(txt):
    return frozenset(x for x in txt.split(',') if x)


def b_group(txt):
    return frozenset(x for x in txt.split('+') if x)


def own_class(classes, rid):
    for c in classes:
        if rid in c:
            return c
    return frozenset()


def fmt(x):
    if isinstance(x, frozenset):
        if x and all(isinstance(y, frozenset) for y in x):
            return ';'.join(sorted('{' + ' '.join(sorted(y)) + '}' for y in x))
        return ' '.join(sorted(x))
    return str(x)


def compare(run, a_rows, b_rows, akey, bkey, mutants):
    A = {akey(r): r for r in a_rows}
    B = {bkey(r): r for r in b_rows}
    out, nd = [], 0
    for k in sorted(set(A) | set(B)):
        a, b = A.get(k), B.get(k)
        diffs = []
        if a is None or b is None:
            diffs.append(('presence', 'A' if a else '-', 'B' if b else '-'))
        else:
            fa, fb = {}, {}
            fa['status'], fb['status'] = a['status'], b['status']
            if a['status'] == 'undefined' or b['status'] == 'undefined':
                fa['reasons'] = frozenset(x for x in a['reasons'].split(';') if x)
                fb['reasons'] = frozenset(x for x in b['reasons'].replace('+', ';').split(';') if x)
            if a['status'] == 'defined' or b['status'] == 'defined':
                rid = k[-1]
                fa['group'], fb['group'] = a_group(a['group']), b_group(b['group'])
                fa['mus'], fb['mus'] = a_sets(a['minimal_unsat_subsets']), b_sets(b['mus'])
                fa['eq_class'] = own_class(a_sets(a['equivalence_class']), rid)
                fb['eq_class'] = own_class(b_sets(b['equivalence_classes']), rid)
                if mutants:
                    fa['decision'], fb['decision'] = a['decision'], b['decision']
                else:
                    contra = a['group_contradiction'] == '1'
                    fa['contradiction'], fb['contradiction'] = contra, b['contradiction'] == 'true'
                    fa['redundancy'] = 'not_assessed' if contra else a['decision']
                    fb['redundancy'] = b['redundancy']
            if not mutants:
                fa['corpus_issue'] = a['corpus_issue'] == '1'
                fb['corpus_issue'] = b['corpus_issue'] == 'true'
            for f in fa:
                if fa[f] != fb[f]:
                    diffs.append((f, fmt(fa[f]), fmt(fb[f])))
        nd += bool(diffs)
        if diffs:
            for f, va, vb in diffs:
                out.append([run, *k, f, va, vb])
        else:
            out.append([run, *k, '', '', ''])
    return out, len(set(A) | set(B)), nd


def main(commit):
    O = os.path.join(AUDIT, '..', '..', '..', 'results', 'rq1_audit', 'rerun', 'audit_corpus')
    D = os.path.join(O, f'compare_py_{commit}')
    rows, summary = [], []
    jobs = [
        ('fixtures', rd(os.path.join(O, 'fixtures_run.csv')), rd(os.path.join(D, 'py_fixtures.csv')),
         lambda r: ('', r['scenario'], r['rule_id']), lambda r: ('', r['input'], r['rule_id']), False),
        ('v2_arr', rd(os.path.join(O, 'v2_arr.csv')), rd(os.path.join(D, 'py_v2_arr.csv')),
         lambda r: ('', r['scenario'], r['rule_id']), lambda r: ('', r['input'], r['rule_id']), False),
        ('v2_ret', rd(os.path.join(O, 'v2_ret.csv')), rd(os.path.join(D, 'py_v2_ret.csv')),
         lambda r: ('', r['scenario'], r['rule_id']), lambda r: ('', r['input'], r['rule_id']), False),
        ('mutants', rd(os.path.join(O, 'mutants_arr.csv')) + rd(os.path.join(O, 'mutants_ret.csv')),
         rd(os.path.join(D, 'py_mutants.csv')),
         lambda r: ('', r['scenario'], r['rule_id']), lambda r: ('', r['file'], r['rule_id']), True),
    ]
    for run, a, b, ka, kb, mut in jobs:
        out, n, nd = compare(run, a, b, ka, kb, mut)
        rows += out
        summary.append((run, n, nd))
    with open(os.path.join(D, 'compare_rows.csv'), 'w', newline='') as f:
        w = csv.writer(f, lineterminator='\n')
        w.writerow(['run', 'unused', 'rule_set', 'rule_id', 'field', 'A_matlab', 'B_python'])
        w.writerows(rows)
    with open(os.path.join(D, 'compare_summary.txt'), 'w') as f:
        for run, n, nd in summary:
            line = f'{run:9s} rules compared {n:4d}  rules with any difference {nd}'
            print(line); f.write(line + '\n')
        diffs = [r for r in rows if r[4]]
        f.write(f'differing fields: {len(diffs)}\n')
        print(f'differing fields: {len(diffs)}')
        for r in diffs:
            print('  ', r); f.write('  ' + ' | '.join(map(str, r)) + '\n')


if __name__ == '__main__':
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else '07a3bf1'))
