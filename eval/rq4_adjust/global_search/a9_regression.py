"""Amendment A9, Stage 4 regression (docs/amendments/A9.md): the planner modes that existed before A9
(fixed, scaled, shaped) must be unchanged by A9 (A9 adds an optional objective weight to p3_plan).
The A8 planner (branch a8-remainder-shape, worktree given) and this planner are run on the same
records in every mode and compared as parsed JSON (floats exactly):
  - the 31 Eq. (8) programs of tag icsa2027-eval's A5 records (27 without a remainder, 4 with);
  - the 64 programs of A8's step-7 export (R-WIND-1, CoCoME RT, 62 MSL rules), which carry A8's split;
and, for the 27 programs without a remainder, every mode against the tag's own plan.
STOP (exit 2) on any difference. Rows carry the records' stamps and both planners' commits.

usage: python a9_regression.py <A8 worktree> <this worktree> <out csv>
"""
import csv
import glob
import importlib.util
import json
import os
import re
import subprocess
import sys
import time


def L(x):
    return x if isinstance(x, list) else ([] if x is None else [x])


def load_planner(root, name):
    sys.path.insert(0, os.path.join(root, 'eval_fix', 'phase2', 'unreal'))
    sys.path.insert(0, os.path.join(root, 'eval_fix', 'phase3_build'))
    spec = importlib.util.spec_from_file_location(name, os.path.join(root, 'eval_fix', 'phase3_build', 'p3_plan.py'))
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m


def commit(root):
    c = subprocess.run(['git', '-C', root, 'rev-parse', '--short=12', 'HEAD'], capture_output=True, text=True).stdout.strip() or 'no-git'
    return c + (' DIRTY' if subprocess.run(['git', '-C', root, 'status', '--porcelain'], capture_output=True, text=True).stdout.strip() else '')


def stamp(line):
    m = re.search(r'analysis=(\S+).*?pin_ok=([01])', line or '')
    return (m.group(1), m.group(2)) if m else ('?', '?')


def diff(a, b, p=''):
    if type(a) is not type(b):
        return [p]
    if isinstance(a, dict):
        return [q for k in sorted(set(a) | set(b)) for q in diff(a.get(k, '<missing>'), b.get(k, '<missing>'), p + '/' + k)]
    if isinstance(a, list):
        return [p + '[len]'] if len(a) != len(b) else [q for i, (x, y) in enumerate(zip(a, b)) for q in diff(x, y, '%s[%d]' % (p, i))]
    return [] if a == b else [p]


def tasks_all(root):
    T = {}
    for f in glob.glob(os.path.join(root, 'eval_fix', '**', '*.json'), recursive=True):
        try:
            for t in L(json.load(open(f, encoding='utf-8'))):
                if isinstance(t, dict) and 'id' in t and 'kind' in t:
                    T.setdefault(t['id'], t)
        except Exception:
            pass
    return T


def plan(m, mode, rec, t):
    m.MODE = mode
    return json.loads(json.dumps(m.plan_task(rec, t)))


def main(a8root, a9root, outf):
    a8 = load_planner(a8root, 'p3_plan_a8'); a9 = load_planner(a9root, 'p3_plan_a9')
    c8, c9 = commit(a8root), commit(a9root)
    T = tasks_all(a9root)
    rows, stop = [], 0
    t0 = time.perf_counter()
    sets = []
    for pf in sorted(glob.glob(os.path.join(a9root, 'results_v21', 'a5', '*', '*_plan.json'))):
        if os.sep + 'fixtures_rerun' + os.sep in pf:
            continue
        P = json.load(open(pf, encoding='utf-8')); tagp = {p['id']: p for p in L(P['tasks'])}
        lines = open(pf.replace('_plan.json', '_info.jsonl'), encoding='utf-8').read().splitlines()
        sets.append(('tag A5 ' + os.path.basename(pf)[:-len('_plan.json')], lines, tagp))
    lines = open(os.path.join(a9root, 'results', 'a8', 'step7', 'step7_info.jsonl'), encoding='utf-8').read().splitlines()
    sets.append(('A8 step-7 export', lines, None))
    for name, lines, tagp in sets:
        st = stamp(lines[0]) if lines and lines[0].startswith('#') else ('?', '?')
        for l in lines:
            if not l.startswith('{'):
                continue
            rec = json.loads(l); tid = rec['task']; lam = bool(rec.get('a_lambda'))
            for mode in ('fixed', 'scaled', 'shaped'):
                p8, p9 = plan(a8, mode, rec, T[tid]), plan(a9, mode, rec, T[tid])
                d = diff(p8, p9)
                row = dict(set=name, task=tid, a_lambda_zero=int(not lam), mode=mode, diffs_vs_A8=len(d), fields=' '.join(d[:5]))
                if tagp is not None and not lam:
                    dt = diff(tagp[tid], p9); row['diffs_vs_tag'] = len(dt)
                    stop += bool(dt)
                stop += bool(d)
                row.update(verdict='identical' if not d and not row.get('diffs_vs_tag') else 'STOP: differs',
                           records_analysis=st[0], pin_ok=st[1], a8_planner=c8, a9_planner=c9)
                rows.append(row)
    keys = []
    for r in rows:
        keys += [k for k in r if k not in keys]
    with open(outf, 'w', newline='', encoding='utf-8') as f:
        f.write('# regression: %d plans compared in %.1f s; differences: %d\n' % (len(rows), time.perf_counter() - t0, stop))
        w = csv.DictWriter(f, keys, lineterminator='\n'); w.writeheader(); w.writerows(rows)
    print('plans compared %d, differences %d' % (len(rows), stop))
    sys.exit(2 if stop else 0)


if __name__ == '__main__':
    main(*sys.argv[1:4])
