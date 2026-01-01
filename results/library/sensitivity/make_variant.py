"""Sensitivity of the library results to the assigned default specification: a copy of results/library/v018 in which
the 207 default-tier sources get v +- p|v| instead of v +- 0.1|v| (the 52 standard-tier sources keep their intervals),
k_min recomputed by kmin.py on the new half-widths, and frozen.sha256 of the copy updated to the variant's kmin.csv
(rules.csv unchanged). The pipeline is then rerun in the copy (run_variant.sh).
usage: python -B make_variant.py <p, e.g. 0.05> <out dir (must not exist)> <library export dir>"""
import csv
import hashlib
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
V = os.path.normpath(os.path.join(HERE, '..', 'v018'))
p, OUT, X = float(sys.argv[1]), os.path.abspath(sys.argv[2]), sys.argv[3]
assert not os.path.exists(OUT), OUT
shutil.copytree(V, OUT, ignore=shutil.ignore_patterns('__pycache__', 'audit_el', 'audit_in'))
for dp, dn, fn in os.walk(OUT):                         # frozen files are read-only in v018; the copy is a variant
    for x in fn:
        os.chmod(os.path.join(dp, x), 0o644)
f = os.path.join(OUT, 'sources_intervals.csv')
lines = open(f, encoding='utf-8').read().splitlines(keepends=True)
head = [l for l in lines if l.startswith('#')]
rows = list(csv.DictReader(l for l in lines if not l.startswith('#')))
n = 0
for r in rows:
    if r['tier'] != 'default':
        continue
    v = float(r['value'])
    assert abs(float(r['lower']) - (v - 0.1 * abs(v))) <= 1e-9 * max(1, abs(v)) and \
        abs(float(r['upper']) - (v + 0.1 * abs(v))) <= 1e-9 * max(1, abs(v)), r      # the default is v +- 0.1|v|
    r['lower'], r['upper'], r['rel_tol'] = repr(v - p * abs(v)), repr(v + p * abs(v)), repr(p)
    n += 1
with open(f, 'w', encoding='utf-8', newline='') as fh:
    fh.writelines(head)
    w = csv.DictWriter(fh, list(rows[0]), lineterminator='\n'); w.writeheader(); w.writerows(rows)
subprocess.run([sys.executable, '-B', os.path.join(OUT, 'kmin.py'), X], check=True, cwd=OUT)
h = {name: hashlib.sha256(open(os.path.join(OUT, name), 'rb').read()).hexdigest() for name in ('rules.csv', 'kmin.csv')}
with open(os.path.join(OUT, 'frozen.sha256'), 'w', encoding='utf-8', newline='\n') as fh:
    fh.write('%s *rules.csv\n%s *kmin.csv\nfrozen variant default +-%g (make_variant.py; rules.csv as v018)\n' % (h['rules.csv'], h['kmin.csv'], p))
print('variant p=%g: %d default sources rewritten; kmin.csv recomputed' % (p, n))
