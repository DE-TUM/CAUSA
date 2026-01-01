"""Shared helpers for the four smoke tests (tests/smoke/smoke_rq*.py). Each smoke test reruns committed
entry points on a small input, writes only into results/<rq>/rerun/smoke/, and compares its output with the
tagged record in results/<rq>/data/. A test passes only if every compared field is equal as text.
"""
import csv
import io
import json
import os
import subprocess
import sys
import time

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))
MATLAB = os.environ.get('MATLAB', 'matlab')


def out_dir(rq):
    d = os.path.join(ROOT, 'results', rq, 'rerun', 'smoke')
    os.makedirs(d, exist_ok=True)
    return d


LAUNCH = [0.0]   # seconds spent launching MATLAB (incl. startup.m), summed over the test's MATLAB calls


def matlab(cmd):
    """run MATLAB in the CAUSA root (MATLAB runs the root's startup.m at launch), then CMD; raise on failure.
    The time outside CMD (launch, licence check, startup.m) is added to LAUNCH."""
    full = "t__ = tic; %s; fprintf('SMOKE_MATLAB_WORK %%.3f\\n', toc(t__));" % cmd
    t0 = time.time()
    r = subprocess.run([MATLAB, '-batch', full], cwd=ROOT, capture_output=True, text=True)
    wall = time.time() - t0
    if r.returncode != 0 or 'CAUSA ready' not in r.stdout:
        raise RuntimeError('MATLAB failed (%d):\n%s\n%s' % (r.returncode, r.stdout[-3000:], r.stderr[-3000:]))
    work = float(next(l.split()[1] for l in r.stdout.splitlines() if l.startswith('SMOKE_MATLAB_WORK')))
    LAUNCH[0] += wall - work
    return r.stdout


def py(script, *args):
    r = subprocess.run([sys.executable, os.path.join(ROOT, script)] + list(args), cwd=ROOT, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError('%s failed (%d):\n%s\n%s' % (script, r.returncode, r.stdout[-3000:], r.stderr[-3000:]))
    return r.stdout


def rows(path):
    t = open(path, encoding='utf-8').read()
    return list(csv.DictReader(io.StringIO('\n'.join(l for l in t.splitlines() if not l.startswith('#')))))


def compare_rows(new, old, key, fields, label):
    """equal as text on FIELDS for every KEY; returns a list of differences."""
    N = {tuple(r[k] for k in key): r for r in new}
    O = {tuple(r[k] for k in key): r for r in old}
    d = []
    if set(N) != set(O):
        d.append('%s: key sets differ (%d new, %d record)' % (label, len(N), len(O)))
    for k in sorted(set(N) & set(O)):
        for f in fields:
            if N[k].get(f) != O[k].get(f):
                d.append('%s %s %s: rerun %r, record %r' % (label, '|'.join(k), f, N[k].get(f), O[k].get(f)))
    return d


def report(name, t0, diffs, checked):
    dt = time.time() - t0
    ok = not diffs
    print('%s %s  %.1f s total, %.1f s MATLAB launch, %.1f s work  (%s)' % (name, 'PASS' if ok else 'FAIL', dt, LAUNCH[0], dt - LAUNCH[0], checked))
    for x in diffs[:20]:
        print('   ', x)
    return ok, dt
