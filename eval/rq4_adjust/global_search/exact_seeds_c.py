"""A9 follow-up: exact-mode seeds = A8 shaped, refined (the better of the A8-seeded and greedy-seeded
runs, results/a9/stage2c) and greedy by contribution (greedy_seeds.json), for the Stage-1 subjects.

usage: python exact_seeds_c.py <repository root> <out json>
"""
import json
import os
import sys


def L(x):
    return x if isinstance(x, list) else ([] if x is None else [x])


def main(root, out):
    a8 = json.load(open(os.path.join(root, 'eval', 'rq4_adjust', 'global_search', 'stage3_seeds.json'), encoding='utf-8'))
    G = json.load(open(os.path.join(root, 'eval', 'rq4_adjust', 'global_search', 'greedy_seeds.json'), encoding='utf-8'))
    R = [json.loads(l) for l in open(os.path.join(root, 'results', 'rq4_adjust', 'data', 'global_search', 'refined_stage2c', 'refined.jsonl'), encoding='utf-8') if l.startswith('{')]
    S1 = [t['id'] for t in json.load(open(os.path.join(root, 'eval', 'rq4_adjust', 'global_search', 'stage1_tasks.json'), encoding='utf-8'))]
    seeds = {}
    for tid in S1:
        s = list(a8.get(tid, []))
        rr = [r for r in R if r['task'] == tid and r['status'] == 'ok']
        if rr:
            b = min(rr, key=lambda r: r['objective'])
            s.append(dict(source='refined (%s seed)' % b['seed'], **dict(zip(L(b['sources']), L(b['k'])))))
        if tid in G:
            s.append(dict(source='greedy', **{k: v for k, v in G[tid].items() if not k.startswith('_')}))
        if s:
            seeds[tid] = s
    json.dump(seeds, open(out, 'w', encoding='utf-8'), indent=1)
    print({k: [x['source'] for x in v] for k, v in seeds.items()})


if __name__ == '__main__':
    main(*sys.argv[1:3])
