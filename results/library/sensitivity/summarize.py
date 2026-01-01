"""Library results per default specification (v018: +-10 %, default05: +-5 %, default20: +-20 %), from each folder's records:
lib_numbers.tex (violated, multi-source, largest = best single removal), run_full_adjust.csv / run_full_summary.txt
(groups and certificates), run_full_revisions.csv (nonlinear revisions confirmed), lib_q3.csv (witness margins),
run_full_E_strategies6.csv (greedy by contribution vs CAUSA, per realizable group). Writes summary.csv here.
usage: python -B summarize.py"""
import csv
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
DIRS = [('+-5 %', os.path.join(HERE, 'default05')), ('+-10 % (v018)', os.path.join(HERE, '..', 'v018')),
        ('+-20 %', os.path.join(HERE, 'default20'))]
rd = lambda p: list(csv.DictReader(l for l in open(p, encoding='utf-8') if not l.startswith('#')))  # noqa: E731


def num(d, name):
    m = re.search(r'\\newcommand\{\\%s\}\{([^}]*)\}' % name, open(os.path.join(d, 'lib_numbers.tex'), encoding='utf-8').read())
    return m.group(1) if m else ''


rows = []
for label, d in DIRS:
    A = rd(os.path.join(d, 'run_full_adjust.csv'))
    real = [r for r in A if r['verdict'] == 'realizable']
    unreal = [r for r in A if r['verdict'] == 'unrealizable']
    nlg = [r for r in real if r['nonlinear_quantities'] not in ('0', '')]
    Q3 = rd(os.path.join(d, 'lib_q3.csv'))
    E6 = rd(os.path.join(d, 'run_full_E_strategies6.csv'))
    diff = [r for r in E6 if abs(float(r['greedy_tightening']) - float(r['causa_tightening'])) > 1e-9 * max(1.0, float(r['causa_tightening']))]
    gmax = max((float(r['gamma']) for r in real if r['nonlinear_quantities'] in ('0', '') and r['gamma']), default=None)
    rows.append({
        'setting': label, 'rules': num(d, 'libRules'), 'violated': num(d, 'libViol'), 'multi_source': num(d, 'libViolMulti'),
        'largest_is_best': '%s of %s' % (num(d, 'libBest'), num(d, 'libMV')), 'groups': len(A),
        'realizable_groups': len(real), 'certified_affine_groups': len(real) - len(nlg), 'max_gap_affine': gmax,
        'confirmed_nonlinear_groups': len(nlg), 'nonlinear_revisions_confirmed': num(d, 'libConf'),
        'unrealizable_groups': len(unreal), 'unrealizable_rules': num(d, 'libUnreal'),
        'unrealizable_clear_margin': sum(float(r['witness_relative_excess']) >= 1e-12 for r in Q3),
        'unrealizable_near_zero': sum(float(r['witness_relative_excess']) < 1e-12 for r in Q3),
        'still_unrealizable_kmin_half_tenth': '%d / %d' % (sum(int(r['rules_failing_kmin_x1/2']) > 0 for r in Q3),
                                                           sum(int(r['rules_failing_kmin_x1/10']) > 0 for r in Q3)),
        'greedy_ne_eq8_groups': len(diff),
        'greedy_ne_eq8': '; '.join('%s %.4g/%.4g' % (r['group'].split('.')[-1], float(r['greedy_tightening']), float(r['causa_tightening'])) for r in diff)})
with open(os.path.join(HERE, 'summary.csv'), 'w', newline='', encoding='utf-8') as f:
    w = csv.DictWriter(f, list(rows[0]), lineterminator='\n'); w.writeheader(); w.writerows(rows)
for r in rows:
    print(r)
