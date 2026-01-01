"""Amendment A8, step 8: the reference-optimum task list. CoCoME RT, R-WIND-1 and the five MSL rules
with the largest A6 ratio of scaled total tightening to tighten-all (results/a6/step6_msl.csv,
committed in d24f698), ties by rule id. Each task carries 'seeds' (rows of k in R_e order):
known revisions that a8_bnb re-propagates as starting incumbents (evaluation only): the shaped
program's k (step 7), tighten-all, greedy by contribution and greedy largest band (committed
records: tag A5 for the two subjects, 4dfceb1 for MSL).

usage: python select_bnb.py <repository root> <MSL task file> <step-7 shaped plan> <prev MSL runs> <out json>
"""
import csv
import glob
import json
import os
import sys


def L(x):
    return x if isinstance(x, list) else ([] if x is None else [x])


def jl(f):
    return {j['task']: j for j in (json.loads(x) for x in open(f, encoding='utf-8') if x.startswith('{'))}


def seeds(plan, runs, R_e):
    out = []
    cj = plan['causa_joint']
    if cj.get('status') == 'ok':
        out.append([cj['k'].get(s, 1.0) for s in R_e])
    ta = runs.get('tighten_all') or {}
    if 'f_lo' in ta:
        out.append([ta['f_lo']] * len(R_e))
    for nm in ('greedy_contrib', 'greedy'):
        g = runs.get(nm) or {}
        if 'cut' in g:
            k = {s: 0.0 for s in L(g.get('removed'))}; k[g['last']] = g['bisect']['f_lo']
            out.append([k.get(s, 1.0) for s in R_e])
    return out


def main(root, msl_tasks, plan7, msl_runs, out):
    rows = list(csv.DictReader(open(os.path.join(root, 'results', 'a6', 'step6_msl.csv'), encoding='utf-8')))
    ratio = {r['rule']: float(r['total_tightening']) / float(r['tighten_all_tightening_prev']) for r in rows}
    top = sorted(ratio, key=lambda r: (-ratio[r], r))[:5]
    P = {p['id']: p for p in json.load(open(plan7, encoding='utf-8'))['tasks']}
    runs = jl(msl_runs)
    for f in glob.glob(os.path.join(root, 'results_v21', 'a5', '*', '*_runs.jsonl')):
        if os.sep + 'fixtures_rerun' + os.sep not in f:
            runs.update(jl(f))
    tasks = []
    for f, tid in (('eval_fix/phase3_build/tasks/cocome_RT.json', 'cocome/RT'), ('eval_fix/phase3_build/tasks/v21.json', 'v21/wind_turbine/R-WIND-1')):
        tasks += [dict(t) for t in L(json.load(open(os.path.join(root, f), encoding='utf-8'))) if t['id'] == tid]
    M = {t['id']: t for t in L(json.load(open(msl_tasks, encoding='utf-8')))}
    tasks += [dict(M[r], a6_ratio_to_tighten_all=ratio[r]) for r in top]
    for t in tasks:
        R_e = sorted(L(P[t['id']]['R_e']))
        t['seed_order'] = R_e
        t['seeds'] = seeds(P[t['id']], runs[t['id']], R_e)
    json.dump(tasks, open(out, 'w', encoding='utf-8'), indent=1)
    for t in tasks:
        print(t['id'], t.get('a6_ratio_to_tighten_all', ''), len(t['seeds']), 'seeds over', t['seed_order'])


if __name__ == '__main__':
    main(*sys.argv[1:6])
