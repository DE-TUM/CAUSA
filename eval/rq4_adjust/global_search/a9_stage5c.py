"""A9 follow-up, Stage 5 tables with two refined seeds (user, 2026-10-08). Reads only.

usage: python a9_stage5c.py <repository root> <out dir>
Per rule (R-WIND-1, CoCoME RT, 62 MSL) and mode:
  shaped   A8 step 7 (as stage5_runs.csv)
  refined  results/a9/stage2c/refined.jsonl: runs from the A8 shaped seed and from the greedy-by-
           contribution seed; the row reports the better (lower total tightening; ties: A8 seed) and
           which seed won; both objectives, and whether the greedy-seeded run improved on the
           greedy seed itself
  exact    results/a9/stage3c (seeds: A8 shaped, refined, greedy), verify.csv (6 subjects)
ratio to greedy by contribution (the greedy seed's TT), ratio to exact. Summary per mode over the 6
exact subjects; counts of winning seeds and of rules where refined improved on the greedy seed.
Writes stage5c_runs.csv and stage5c_summary.csv.
"""
import csv
import json
import os
import statistics
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', '..', 'approach', 'adjust'))
import p3_plan  # noqa: E402


def L(x):
    return x if isinstance(x, list) else ([] if x is None else [x])


def jl(f):
    return {j['task']: j for j in (json.loads(x) for x in open(f, encoding='utf-8') if x.startswith('{'))}


def main(root, out):
    code = subprocess.run(['git', '-C', root, 'rev-parse', '--short=12', 'HEAD'], capture_output=True, text=True).stdout.strip() or 'no-git'
    a8 = {r['task']: r for r in csv.DictReader(open(os.path.join(root, 'results', 'rq4_adjust', 'data', 'shaped', 'a8_step7_results.csv'), encoding='utf-8'))}
    p8 = {p['id']: p for p in json.load(open(os.path.join(root, 'results', 'rq4_adjust', 'data', 'shaped', 'a8_step7', 'step7_plan_shaped.json')))['tasks']}
    info8 = jl(os.path.join(root, 'results', 'rq4_adjust', 'data', 'shaped', 'a8_step7', 'step7_info.jsonl'))
    tasks = {t['id']: t for t in json.load(open(os.path.join(root, 'eval', 'rq4_adjust', 'global_search', 'stage2_tasks.json')))}
    G = json.load(open(os.path.join(root, 'eval', 'rq4_adjust', 'global_search', 'greedy_seeds.json'), encoding='utf-8'))
    RR = [json.loads(l) for l in open(os.path.join(root, 'results', 'rq4_adjust', 'data', 'global_search', 'refined_stage2c', 'refined.jsonl'), encoding='utf-8') if l.startswith('{')]
    ex = {}
    d3 = os.path.join(root, 'results', 'rq4_adjust', 'data', 'global_search', 'exact_stage3c')
    for f in sorted(os.listdir(d3)):
        if f.endswith('_exact.json'):
            d = json.load(open(os.path.join(d3, f), encoding='utf-8')); ex[d['task']] = d
    ver = {r['task']: r for r in csv.DictReader(l for l in open(os.path.join(d3, 'verify.csv'), encoding='utf-8') if not l.startswith('#'))}
    rows = []
    for tid in a8:
        g = G[tid]['_objective']
        E = ex.get(tid); tex = E['incumbent_objective'] if E else None
        t0 = time.perf_counter(); p3_plan.MODE = 'shaped'; p3_plan.plan_task(info8[tid], tasks[tid]); tp = time.perf_counter() - t0
        tt = float(a8[tid]['total_tightening'])
        rows.append(dict(task=tid, mode='shaped', total_tightening=tt, k=json.dumps(p8[tid]['causa_joint'].get('k'), sort_keys=True),
                         r_prime_over_eps=float(a8[tid]['r_prime_over_eps']), certificate=a8[tid]['certificate'], gamma_or_gap=float(a8[tid]['gamma']),
                         propagations=2, replays_or_boxes='', wall_s=tp, wall_note='planning only (Python)',
                         greedy_seed_tightening=g, ratio_to_greedy_contrib=tt / g, ratio_to_exact=tt / tex if tex else None,
                         source='A8 step 7 (1569a56)'))
        rr = {r['seed']: r for r in RR if r['task'] == tid and r['status'] == 'ok'}
        if rr:
            ra, rg = rr.get('A8 shaped'), rr.get('greedy')
            best = min([x for x in (ra, rg) if x], key=lambda r: (r['objective'], r['seed'] != 'A8 shaped'))
            tt = best['objective']
            rows.append(dict(task=tid, mode='refined', total_tightening=tt, k=json.dumps(dict(zip(L(best['sources']), L(best['k']))), sort_keys=True),
                             r_prime_over_eps=best['r_prime'] / best['eps'],
                             certificate='candidate %s; round %d of %d; stop: %s' % (best['candidate'], best['accepted_round'], best['rounds'], best['stop_rule']),
                             gamma_or_gap=best['gap'], propagations=sum(x['propagations'] for x in (ra, rg) if x),
                             replays_or_boxes=sum(x.get('replays', 0) for x in (ra, rg) if x), wall_s=sum(x['wall_s'] for x in (ra, rg) if x),
                             wall_note='both seeded runs', winning_seed=best['seed'],
                             refined_from_A8_tightening=ra['objective'] if ra else None, refined_from_greedy_tightening=rg['objective'] if rg else None,
                             greedy_seed_tightening=g,
                             refined_improved_on_greedy_seed=(int(rg['objective'] < rg['start_objective']) if rg else None),
                             ratio_to_greedy_contrib=tt / g, ratio_to_exact=tt / tex if tex else None, source='A9 follow-up refined (stage2c)'))
        if E:
            v = ver[tid]
            rows.append(dict(task=tid, mode='exact', total_tightening=tex, k=json.dumps(E['k'], sort_keys=True),
                             r_prime_over_eps=float(v['r_prime']) / E['eps'],
                             certificate='replay %s; MATLAB equal %s; B&B %s, lower bound %.6g (unresolved %s); incumbent from %s' % (E['replay_value_at_incumbent'], v['equal'], E['status'], E['lower_bound'], E['unresolved'], E['incumbent_from']),
                             gamma_or_gap=E['gap'], propagations=1, replays_or_boxes=E['boxes'], wall_s=E['wall_s'], wall_note='Python B&B; plus one MATLAB re-propagation',
                             greedy_seed_tightening=g, ratio_to_greedy_contrib=tex / g, ratio_to_exact=1.0, source='A9 follow-up exact (stage3c)',
                             cora_hw_at_incumbent=E['cora_hw_at_incumbent'], true_inner_hw_at_incumbent=E['true_inner_hw_at_incumbent'],
                             lower_bound=E['lower_bound'], unresolved_boxes=E['unresolved']))
    keys = []
    for x in rows:
        keys += [k for k in x if k not in keys]
    with open(os.path.join(out, 'stage5c_runs.csv'), 'w', newline='', encoding='utf-8') as f:
        f.write('# A9 follow-up stage 5, tables built at %s\n' % code)
        w = csv.DictWriter(f, keys, lineterminator='\n'); w.writeheader(); w.writerows(rows)
    summ = []
    for mode in ('shaped', 'refined', 'exact'):
        rr = [x for x in rows if x['mode'] == mode and x['task'] in ex]
        ra = [x['ratio_to_exact'] for x in rr if x['ratio_to_exact'] is not None]
        wa = [x['wall_s'] for x in rows if x['mode'] == mode]
        rg = [x['ratio_to_greedy_contrib'] for x in rows if x['mode'] == mode]
        row = dict(mode=mode, subjects_with_exact=len(ra), median_ratio_to_exact=statistics.median(ra) if ra else None,
                   max_ratio_to_exact=max(ra) if ra else None, median_ratio_to_greedy=statistics.median(rg), max_ratio_to_greedy=max(rg),
                   median_wall_s=statistics.median(wa) if wa else None, n=len(wa))
        if mode == 'refined':
            ref = [x for x in rows if x['mode'] == 'refined']
            row.update(won_A8_seed=sum(x['winning_seed'] == 'A8 shaped' for x in ref), won_greedy_seed=sum(x['winning_seed'] == 'greedy' for x in ref),
                       improved_on_greedy_seed=sum(x['refined_improved_on_greedy_seed'] == 1 for x in ref))
        summ.append(row)
    keys = []
    for x in summ:
        keys += [k for k in x if k not in keys]
    with open(os.path.join(out, 'stage5c_summary.csv'), 'w', newline='', encoding='utf-8') as f:
        f.write('# A9 follow-up stage 5 summary at %s\n' % code)
        w = csv.DictWriter(f, keys, lineterminator='\n'); w.writeheader(); w.writerows(summ)
    for s in summ:
        print(s)


if __name__ == '__main__':
    main(*sys.argv[1:3])
