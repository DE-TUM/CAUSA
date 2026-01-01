"""Patch run_full.py: Adjust per group (connected components of the rule-source graph)."""
import os

HERE = os.path.dirname(os.path.abspath(__file__))
p = os.path.join(HERE, 'run_full.py')
t = open(p, encoding='utf-8').read()
start = t.index("for (L, key), zs in sorted(by_sys.items()):\n    viol_all")
end = t.index("with open(os.path.join(OUT, 'run_full_adjust.csv')")
new = open(os.path.join(HERE, 'adjust_groups_block.py'), encoding='utf-8').read()
t = t[:start] + new + t[end:]
reps = [
    ("w.writerow(['library', 'system_key', 'violated_quantities', 'sources_in_lp',", "w.writerow(['library', 'group', 'violated_quantities', 'sources_in_lp',"),
    ("'k', 'bound', 'r_before', 'r_after_model', 'counterfactual'])",
     "'k', 'bound', 'r_before', 'r_after_model', 'counterfactual', 'group', 'group_size', 'unrealizable_by'])"),
    ("f.write('# Adjust per system: Eq. 8 over its violated quantities,", "f.write('# Adjust per group (rules sharing sources): Eq. 8 once per group,"),
    ("print('Adjust: %d systems with a violation: %s' % (len(adj_rows), dict(v)))",
     "print('Adjust: %d groups (%d with more than one rule): %s' % (len(adj_rows), sum(int(r[2]) > 1 for r in adj_rows), dict(v)))"),
]
for a, b in reps:
    assert t.count(a) == 1, a
    t = t.replace(a, b)
open(p, 'w', encoding='utf-8').write(t)
print('patched')
