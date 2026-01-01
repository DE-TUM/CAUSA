"""AADL gates G1, G2, G4 (subjects/aadl/GATES.md): evaluation of the MATLAB outputs, per variant.
  G1  subjects/aadl/expected_causa.csv (check_states): max relative difference of CAUSA's D against expected.csv
  G2  results/rq3_score/rerun/aadl/<s>/aadl_<s>_runs.jsonl (run_p3): joint revision per violated task -- status,
      re-propagation readback, objective (cut = sum(1 - k)) against expected_revisions.csv (mag) and
      expected_valhi.csv (limit_hi, value bounds); revision vectors are not compared
  G4  the 36 distinct mag_arr rules (subject, element, bound, variant-A interval): violated, several sources, a source
      in another view than the rule's element, groups sharing sources, joint revision cheaper than greedy by
      contribution
Writes subjects/aadl/gates/G1.csv, G2.csv, G4.csv; prints the summaries. usage: python -I eval_gates.py <worktree> <outdir>"""
import csv
import glob
import json
import os
import sys
from collections import defaultdict

WT, G = sys.argv[1], sys.argv[2]                 # G: output folder (copied into subjects/aadl/gates/ for the commit)
A = os.path.join(WT, 'subjects', 'aadl')
os.makedirs(G, exist_ok=True)
rd = lambda p: list(csv.DictReader(l for l in open(p, encoding='utf-8') if not l.startswith('#')))  # noqa: E731


def rel(a, b):
    a, b = float(a), float(b)
    return abs(a - b) / abs(b) if b != 0 else abs(a - b)


def write(name, header, rows):
    with open(os.path.join(G, name), 'w', encoding='utf-8', newline='') as f:
        w = csv.writer(f, lineterminator='\n')
        w.writerow(header)
        w.writerows(rows)


# ---------------------------------------------------------------- G1
def g1():
    p = os.path.join(A, 'expected_causa.csv')
    if not os.path.exists(p):
        print('G1: no expected_causa.csv'); return
    r = rd(p)
    out, per = [], defaultdict(lambda: [0, 0, 0.0, 0])
    for x in r:
        ok = x['causa_lo'] not in ('', 'NaN')
        d = max(rel(x['causa_lo'], x['lo']), rel(x['causa_hi'], x['hi'])) if ok else float('nan')
        v = per[x['variant']]
        v[0] += 1; v[1] += int(ok); v[2] = max(v[2], d) if ok else v[2]; v[3] += int(x['causa_verdict_agrees'] in ('1', 'true', 'True'))
        out.append([x['subject'], x['variant'], x['scenario'], x['rule'], x['kind'], x['lo'], x['hi'], x['causa_lo'], x['causa_hi'], d,
                    x['verdict'], x['causa_verdict_agrees']])
    write('G1.csv', ['subject', 'variant', 'scenario', 'rule', 'kind', 'lo', 'hi', 'causa_lo', 'causa_hi', 'max_rel_diff', 'verdict',
                     'causa_verdict_agrees'], out)
    for v in sorted(per):
        n, ok, mx, va = per[v]
        print('G1 variant %s: rows %d, D defined %d, max relative difference %.3e, verdict agrees %d -> %s'
              % (v, n, ok, mx, va, 'PASS' if ok == n and mx <= 1e-9 else 'FAIL'))


# ---------------------------------------------------------------- G2 and the joint-vs-greedy part of G4
def runs():
    R = {}
    for f in glob.glob(os.path.join(WT, 'results', 'rq3_score', 'rerun', 'aadl_g2', '*', '*_runs.jsonl')):
        for l in open(f, encoding='utf-8'):
            if l.startswith('#') or not l.strip():
                continue
            x = json.loads(l)
            R[x['task']] = x
    return R


def tasks():
    T = {}
    for f in glob.glob(os.path.join(A, '*', 'tasks_violated.json')):
        for t in json.load(open(f, encoding='utf-8')):
            T[t['id']] = t
    return T


def g2(R, T):
    exm = {(x['variant'], x['rule']): x for x in rd(os.path.join(A, 'expected_revisions.csv'))}
    exv = {(x['variant'], x['rule']): x for x in rd(os.path.join(A, 'expected_valhi.csv'))}
    # expected_valhi.csv rounds to 9 significant digits (oracle r6); the unrounded oracle objectives
    # (valhi_unrounded.py, next to the output folder) replace least_revision_total_cut where available
    for fn, ex in (('valhi_unrounded.csv', exv), ('revisions_unrounded.csv', exm)):
        unr = os.path.join(G, '..', fn)
        if os.path.exists(unr):
            for x in rd(unr):
                e = ex.get((x['variant'], x['rule']))
                if e is not None:
                    e['rounded_cut'] = e['least_revision_total_cut']
                    e['least_revision_total_cut'] = x['total_cut']
    out, per = [], defaultdict(lambda: defaultdict(int))
    for tid, t in sorted(T.items()):
        v = t.get('variant', 'A')
        rule = tid.split('/', 2)[2]
        x = R.get(tid)
        p = per[(v, t['kind'])]
        p['tasks'] += 1
        if x is None:
            p['no_record'] += 1; out.append([tid, v, t['kind'], 'no record'] + [''] * 7); continue
        cj = x.get('causa_joint', {})
        st = cj.get('status', '')
        e = exm.get((v, rule)) if t['kind'] == 'mag' else exv.get((v, rule))
        exp_cut = e.get('least_revision_total_cut', '') if e else ''
        exp_real = (e.get('realizable', 'yes') if e else '')
        certified = st == 'ok' and cj.get('resolved') is True and cj.get('readback_equal') is True
        d = rel(cj['cut'], exp_cut) if (st == 'ok' and exp_cut not in ('', None)) else ''
        if st == 'ok':
            p['ok'] += 1; p['certified_confirmed'] += int(certified)
            p['objective_match'] += int(d != '' and d <= 1e-9)
        else:
            p['status_' + st] += 1
        p['expected_unrealizable'] += int(exp_real == 'no')
        out.append([tid, v, t['kind'], st, cj.get('cut', ''), exp_cut, d, exp_real, cj.get('resolved', ''), cj.get('readback_equal', ''),
                    cj.get('value_independent', '')])
    write('G2.csv', ['task', 'variant', 'kind', 'causa_joint_status', 'cut', 'expected_cut', 'rel_diff', 'expected_realizable',
                     'resolved', 'readback_equal', 'value_reprop'], out)
    for k in sorted(per):
        print('G2 variant %s %-8s %s' % (k[0], k[1], dict(per[k])))


# ---------------------------------------------------------------- G4
def g4(R, T):
    e = rd(os.path.join(A, 'expected.csv'))
    aint = {(x['subject'], x['scenario'], x['element'], x['bound']): (x['lo'], x['hi'])
            for x in e if x['variant'] == 'A' and x['kind'] == 'mag_arr'}
    # B scenario ids may differ from A: map through (subject, element, bound) when the scenario is not found
    a_by_elem = defaultdict(set)
    for (s, sc, el, b), iv in aint.items():
        a_by_elem[(s, el, b)].add(iv)
    out = []
    for v in ('A', 'B'):
        rules = {}
        rows = [x for x in e if x['variant'] == v and x['kind'] == 'mag_arr']
        for x in rows:
            sc = x['scenario'][:-2] if v == 'B' and x['scenario'].endswith('_b') else x['scenario']   # B scenario = A + '_b'
            iv = aint.get((x['subject'], sc, x['element'], x['bound']))
            if iv is None:
                ivs = a_by_elem[(x['subject'], x['element'], x['bound'])]
                iv = sorted(ivs)[0] if len(ivs) == 1 else ('?', x['scenario'])
            k = (x['subject'], x['element'], x['bound'], iv)
            rules.setdefault(k, []).append(x)
        n = len(rules)
        viol = sum(any(r['verdict'] == 'violated' for r in rs) for rs in rules.values())
        multi = sum(any(len([s for s in r['shares'].split(';') if s]) > 1 for r in rs) for rs in rules.values())
        cross = sum(any(r['cross_view'] == 'yes' for r in rs) for rs in rules.values())
        # groups sharing sources: per scenario, rules linked by a shared source (shares column names the sources)
        groups = 0
        by_sc = defaultdict(list)
        for x in rows:
            by_sc[(x['subject'], x['scenario'])].append({s.split('=')[0] for s in x['shares'].split(';') if s})
        shared_groups = set()
        for (s, sc), ss in by_sc.items():
            parent = list(range(len(ss)))

            def f(i):
                while parent[i] != i:
                    i = parent[i]
                return i
            for i in range(len(ss)):
                for j in range(i + 1, len(ss)):
                    if ss[i] & ss[j]:
                        parent[f(i)] = f(j)
            comp = defaultdict(list)
            for i in range(len(ss)):
                comp[f(i)].append(i)
            for c in comp.values():
                if len(c) > 1:
                    groups += 1
                    shared_groups.add((s, sc, len(c)))
        # joint vs greedy by contribution, on the violated mag tasks with a record
        cheaper, compared = [], 0
        for tid, t in T.items():
            if t.get('variant', 'A') != v or t['kind'] != 'mag' or tid not in R:
                continue
            x = R[tid]; cj, gc = x.get('causa_joint', {}), x.get('greedy_contrib', {})
            if cj.get('status') == 'ok' and gc.get('status') == 'ok' and 'cut' in gc:
                compared += 1
                if cj['cut'] < gc['cut'] - 1e-9 * max(1, abs(gc['cut'])):
                    cheaper.append((tid, cj['cut'], gc['cut']))
        print('G4 variant %s: distinct mag_arr rules %d; violated %d; several sources %d; a source in another view %d; '
              'scenario groups of rules sharing sources %d; joint cheaper than greedy-by-contribution %d of %d compared'
              % (v, n, viol, multi, cross, groups, len(cheaper), compared))
        for c in cheaper:
            print('    cheaper: %s joint %.6g greedy %.6g' % c)
        out.append([v, n, viol, multi, cross, groups, len(cheaper), compared])
    write('G4.csv', ['variant', 'mag_arr_rules', 'violated', 'several_sources', 'source_in_other_view', 'groups_sharing_sources',
                     'joint_cheaper_than_greedy', 'tasks_compared'], out)


g1()
R, T = runs(), tasks()
print('run_p3 records %d, violated tasks %d' % (len(R), len(T)))
g2(R, T)
g4(R, T)
