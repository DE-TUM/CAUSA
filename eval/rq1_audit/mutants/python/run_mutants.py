"""Run 3: implementation B on the mutated rule sets (audit/mutants/, rule-audit 9243004).

One CSV for the run (results/mutants.csv, one row per rule per mutant), plus a
comparison of every mutant with its own 'expected' block (results/mutants_compare.csv).
The scorer audit/tools/score_mutants.py and the MATLAB results in audit/out/ are
not read.

Decision per rule, in the mutant files' vocabulary:
  undefined / not_modelled   the rule's status
  contradiction              defined, in a contradictory group, and in some MUS
  in_contradictory_group_not_in_mus   defined, in a contradictory group, in no MUS
  irredundant / redundant / vacuous   otherwise (our redundancy)
"""
import csv
import os

from checker import audit
from model import load

HERE = os.path.dirname(os.path.abspath(__file__))
AUD = os.path.join(HERE, '..')


def decision(r, g, rid):
    if r['status'] != 'defined':
        return r['status']
    if r['redundancy'] == 'not_assessed':
        in_mus = g is not None and any(rid in mu for mu in g['mus'])
        return 'contradiction' if in_mus else 'in_contradictory_group_not_in_mus'
    return r['redundancy']


def norm(groups):
    return sorted(sorted(g) for g in groups)


def main():
    # audit-v21 (I/O only, no decision code changed): the index carries a '# provenance' line; outputs go to
    # --out DIR as py_mutants.csv / py_mutants_compare.csv, each with this run's stamp line first
    import argparse, sys
    sys.path.insert(0, AUD)   # CAUSA: the audit tools sit in eval/rq1_audit/mutants
    import provenance
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', default=os.path.join(HERE, '..', '..', '..', '..', 'results', 'rq1_audit', 'rerun', 'py'))
    out = os.path.abspath(ap.parse_args().out)
    stamp = provenance.stamp_line(__file__, ['audit/mutants/index.csv', 'audit/mutants/v2_*/M*/*.json'])
    idx = provenance.rows(os.path.join(AUD, 'mutants', 'index.csv'))
    rows, cmp_rows = [], []
    n_ok = 0
    for m in idx:
        d = load(os.path.join(AUD, m['file']))
        res = audit(d)
        exp = d['expected']
        inj = set(d['mutation']['injected'])
        diffs = []
        for rid, r in res['rules'].items():
            g = next((g for g in res['groups'] if g['base_elements'] == r['group']), None) if r['group'] else None
            dec = decision(r, g, rid)
            rows.append({'file': m['file'], 'reading': m['reading'], 'op': m['op'], 'rule_id': rid,
                         'element': r['element'], 'status': r['status'], 'reasons': '+'.join(r['reasons']),
                         'group': '+'.join(r['group'] or []), 'decision': dec,
                         'mus': '' if g is None else '|'.join('+'.join(x) for x in g['mus']),
                         'equivalence_classes': '' if g is None else '|'.join('+'.join(x) for x in g['equivalence_classes'])})
            e = exp['rules'].get(rid)
            if e is None:
                diffs.append('%s: not in expected' % rid)
                continue
            if e['status'] != r['status']:
                diffs.append('%s: status %s vs expected %s' % (rid, r['status'], e['status']))
            if e['decision'] != dec:
                diffs.append('%s: decision %s vs expected %s' % (rid, dec, e['decision']))
        for rid in exp['rules']:
            if rid not in res['rules']:
                diffs.append('%s: expected but absent' % rid)
        # the mutant group: the group whose base elements contain the declared base
        mg = exp['mutant_group']
        base = mg['base']
        grp = [g for g in res['groups'] if base in g['base_elements']]
        if len(grp) != 1:
            diffs.append('mutant group with base %s: found %d groups' % (base, len(grp)))
        else:
            g = grp[0]
            if norm(g['mus']) != norm(mg['mus']):
                diffs.append('mutant group mus %s vs expected %s' % (norm(g['mus']), norm(mg['mus'])))
            got_eq = norm(c for c in g['equivalence_classes'] if inj & set(c))
            if got_eq != norm(mg['equivalence_classes_with_injected']):
                diffs.append('mutant group equivalence (with injected) %s vs expected %s'
                             % (got_eq, norm(mg['equivalence_classes_with_injected'])))
        # every other group: no MUS and no equivalence class (as at baseline)
        for g in res['groups']:
            if base in g['base_elements']:
                continue
            if g['mus'] or g['equivalence_classes']:
                diffs.append('other group %s: mus %s eq %s (expected none)'
                             % (g['base_elements'], g['mus'], g['equivalence_classes']))
        ok = not diffs
        n_ok += ok
        cmp_rows.append({'file': m['file'], 'reading': m['reading'], 'op': m['op'], 'class': m['class'],
                         'control': m['control'], 'matches_expected': str(ok).lower(),
                         'differences': ' ; '.join(diffs)})
    os.makedirs(out, exist_ok=True)
    with open(os.path.join(out, 'py_mutants.csv'), 'w', newline='', encoding='utf-8') as f:
        f.write(stamp + '\n')
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader(); w.writerows(rows)
    with open(os.path.join(out, 'py_mutants_compare.csv'), 'w', newline='', encoding='utf-8') as f:
        f.write(stamp + '\n')
        w = csv.DictWriter(f, fieldnames=list(cmp_rows[0]))
        w.writeheader(); w.writerows(cmp_rows)
    print('mutants: %d, match their expected block: %d, differ: %d' % (len(idx), n_ok, len(idx) - n_ok))
    from collections import Counter
    by = Counter((r['reading'], r['op'], r['matches_expected']) for r in cmp_rows)
    for k in sorted(by):
        print('  %s %s %s: %d' % (k[0], k[1], 'match' if k[2] == 'true' else 'DIFFER', by[k]))
    for r in cmp_rows:
        if r['matches_expected'] != 'true':
            print('DIFF', r['file'], '|', r['differences'][:400])


if __name__ == '__main__':
    main()
