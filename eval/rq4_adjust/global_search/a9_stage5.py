"""Amendment A9, Stage 5 tables (docs/amendments/A9.md). Reads only.

usage: python a9_stage5.py <repository root> <out dir>
Per subject (R-WIND-1, CoCoME RT, 62 MSL rules) and mode:
  shaped   A8 step 7 (results/a8/step7_results.csv, step7_plan_shaped.json): TT, k, r'/eps (MATLAB
           re-propagation), certificate and gamma; cost: 2 propagations (export, re-propagation) and
           the planning wall time measured here (Python re-plan of the A8 export)
  refined  results/a9/stage2b/refined.jsonl (4799e7e): TT, k, r'/eps (replay for the 6 gate
           subjects, MATLAB otherwise), certificate point and gamma of the accepted round,
           propagations, replays, wall time
  exact    results/a9/stage3b (0277d38 incumbents re-propagated in MATLAB, verify.csv): TT, k,
           r'/eps, B&B gap, box evaluations, wall time (6 subjects)
ratio to greedy by contribution (A8 step 7 column), ratio to exact (6 subjects); no step-8 optimum
exists (A8 step 8 was not run; superseded). Summary per mode over the 6 exact subjects: median and
maximum ratio to exact, median wall time. Writes stage5_runs.csv and stage5_summary.csv.
"""
import csv
import json
import os
import statistics
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'phase3_build'))
import p3_plan  # noqa: E402


def L(x):
    return x if isinstance(x, list) else ([] if x is None else [x])


def jl(f):
    return {j['task']: j for j in (json.loads(x) for x in open(f, encoding='utf-8') if x.startswith('{'))}


def main(root, out):
    os.makedirs(out, exist_ok=True)
    code = subprocess.run(['git', '-C', root, 'rev-parse', '--short=12', 'HEAD'], capture_output=True, text=True).stdout.strip() or 'no-git'
    a8 = {r['task']: r for r in csv.DictReader(open(os.path.join(root, 'results', 'a8', 'step7_results.csv'), encoding='utf-8'))}
    p8 = {p['id']: p for p in json.load(open(os.path.join(root, 'results', 'a8', 'step7', 'step7_plan_shaped.json')))['tasks']}
    info8 = jl(os.path.join(root, 'results', 'a8', 'step7', 'step7_info.jsonl'))
    tasks = {t['id']: t for t in json.load(open(os.path.join(root, 'eval_fix', 'a9', 'stage2_tasks.json')))}
    ref = jl(os.path.join(root, 'results', 'a9', 'stage2b', 'refined.jsonl'))
    ex = {}
    for f in sorted(os.listdir(os.path.join(root, 'results', 'a9', 'stage3b'))):
        if f.endswith('_exact.json'):
            d = json.load(open(os.path.join(root, 'results', 'a9', 'stage3b', f), encoding='utf-8')); ex[d['task']] = d
    ver = {r['task']: r for r in csv.DictReader(l for l in open(os.path.join(root, 'results', 'a9', 'stage3b', 'verify.csv'), encoding='utf-8') if not l.startswith('#'))}
    rows = []
    for tid in a8:
        g = float(a8[tid]['greedy_contrib_tightening']) if a8[tid]['greedy_contrib_tightening'] else None
        E = ex.get(tid); tex = E['incumbent_objective'] if E else None
        # shaped
        t0 = time.perf_counter(); p3_plan.MODE = 'shaped'; p3_plan.plan_task(info8[tid], tasks[tid]); tp = time.perf_counter() - t0
        tt = float(a8[tid]['total_tightening'])
        rows.append(dict(task=tid, mode='shaped', total_tightening=tt, k=json.dumps(p8[tid]['causa_joint'].get('k'), sort_keys=True),
                         r_prime_over_eps=float(a8[tid]['r_prime_over_eps']), certificate=a8[tid]['certificate'], gamma_or_gap=float(a8[tid]['gamma']),
                         propagations=2, replays_or_boxes='', wall_s=tp, wall_note='planning only (Python); export and re-propagation not timed in A8',
                         ratio_to_greedy_contrib=tt / g if g else None, ratio_to_exact=tt / tex if tex else None,
                         source='A8 step 7 (1569a56); planning time re-measured at ' + code))
        r = ref.get(tid)
        if r and r['status'] == 'ok':
            tt = r['objective']
            rows.append(dict(task=tid, mode='refined', total_tightening=tt, k=json.dumps(dict(zip(L(r['sources']), L(r['k']))), sort_keys=True),
                             r_prime_over_eps=r['r_prime'] / r['eps'], certificate='exact (A8 shaped relative to the base), candidate %s; round %d of %d; stop: %s' % (r['candidate'], r['accepted_round'], r['rounds'], r['stop_rule']),
                             gamma_or_gap=r['gap'], propagations=r['propagations'], replays_or_boxes=r.get('replays', 0), wall_s=r['wall_s'], wall_note='',
                             ratio_to_greedy_contrib=tt / g if g else None, ratio_to_exact=tt / tex if tex else None, source='A9 stage 2 (4799e7e)'))
        if E:
            v = ver[tid]
            rows.append(dict(task=tid, mode='exact', total_tightening=tex, k=json.dumps(E['k'], sort_keys=True),
                             r_prime_over_eps=float(v['r_prime']) / E['eps'], certificate='replay %s; MATLAB re-propagation equal %s; B&B %s, lower bound %.6g (unresolved %s)' % (E['replay_value_at_incumbent'], v['equal'], E['status'], E['lower_bound'], E['unresolved']),
                             gamma_or_gap=E['gap'], propagations=1, replays_or_boxes=E['boxes'], wall_s=E['wall_s'], wall_note='Python B&B; plus one MATLAB re-propagation',
                             ratio_to_greedy_contrib=tex / g if g else None, ratio_to_exact=1.0, source='A9 stage 3 (0277d38)',
                             cora_hw_at_incumbent=E['cora_hw_at_incumbent'], true_inner_hw_at_incumbent=E['true_inner_hw_at_incumbent']))
    keys = []
    for x in rows:
        keys += [k for k in x if k not in keys]
    with open(os.path.join(out, 'stage5_runs.csv'), 'w', newline='', encoding='utf-8') as f:
        f.write('# A9 stage 5, tables built at %s\n' % code)
        w = csv.DictWriter(f, keys, lineterminator='\n'); w.writeheader(); w.writerows(rows)
    summ = []
    for mode in ('shaped', 'refined', 'exact'):
        rr = [x for x in rows if x['mode'] == mode and x['task'] in ex]
        ra = [x['ratio_to_exact'] for x in rr if x['ratio_to_exact'] is not None]
        wa = [x['wall_s'] for x in rows if x['mode'] == mode]
        summ.append(dict(mode=mode, subjects_with_exact=len(ra), median_ratio_to_exact=statistics.median(ra) if ra else None,
                         max_ratio_to_exact=max(ra) if ra else None, median_wall_s=statistics.median(wa) if wa else None, n_wall=len(wa)))
    with open(os.path.join(out, 'stage5_summary.csv'), 'w', newline='', encoding='utf-8') as f:
        f.write('# A9 stage 5 summary at %s\n' % code)
        w = csv.DictWriter(f, list(summ[0]), lineterminator='\n'); w.writeheader(); w.writerows(summ)
    for s in summ:
        print(s)


if __name__ == '__main__':
    main(*sys.argv[1:3])
