"""A5 item 2 (pre-registered cde7c70): the coupled fixtures as reported results, from the A5 fixture
run (results/a5/fixtures). The cases:
- (a) cancellation and (c) joint revision differs: Q02_coupling_reversal;
- (b) removal increases magnitude: Q11_running_example;
- Q10_codeviating_rounding: an additional coupled case.

For each case the report gives:
- r_e and all a_e(s);
- the coupling rows of Xi_e (origin, sources, rhs);
- what-if ranking (re-propagated single removals) against contribution ranking;
- the three revisions (CAUSA-joint, the no-constraint ablation, greedy_contrib) with k, total
  tightening and re-propagated magnitude, plus CAUSA's exact certificate (certified r_hat, dual
  upper bound, gap, Proposition 1).

usage: python coupled_fixtures.py <results/a5/fixtures> <out dir>   writes coupled_fixtures.md
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', 'common'))
from prov import nocomment, stamp_line  # noqa: E402

CASES = [('Q02_coupling_reversal', '(a) cancellation; (c) joint revision differs'),
         ('Q11_running_example', '(b) removal increases the magnitude (paper running example, checkout variant)'),
         ('Q10_codeviating_rounding', 'additional: co-deviating sources, rounding raises r_e')]


def L(x):
    return x if isinstance(x, list) else ([] if x is None else [x])


def jl(f):
    return {r['task']: r for r in (json.loads(x) for x in nocomment(open(f, encoding='utf-8')) if x.strip())}


def g(x):
    return '%.12g' % x if isinstance(x, (int, float)) else str(x)


def kstr(k):
    return ', '.join('%s=%s' % (s, g(v)) for s, v in sorted(k.items())) if k else '-'


def main(d, out):
    info, runs = jl(os.path.join(d, 'fixtures_info.jsonl')), jl(os.path.join(d, 'fixtures_runs.jsonl'))
    P = json.load(open(os.path.join(d, 'fixtures_plan.json'), encoding='utf-8'))
    plan = {t['id']: t for t in L(P['tasks'] if isinstance(P, dict) else P)}
    srcs = [os.path.join(d, f) for f in ('fixtures_info.jsonl', 'fixtures_plan.json', 'fixtures_runs.jsonl')]
    o = [stamp_line(srcs, 'eval_fix/a5/coupled_fixtures.py').strip(), '',
         '# Coupled fixtures: reported results (A5 item 2)', '']
    for fid, what in CASES:
        i, r, p = info[fid], runs[fid], plan[fid]
        s = i['sys']; own = L(s['owner']); R = [L(x) for x in L(s.get('R'))]; org = L(s.get('origin')); rhs = L(s.get('rhs'))
        a = {x['name']: x['a'] for x in L(i['sources'])}
        rem = {x['source']: x['value'] for x in L(r['removal'])}
        rank_a = sorted(a, key=lambda q: (-a[q], q)); rank_w = sorted(rem, key=lambda q: (rem[q], q))
        o += ['## %s: %s' % (fid, what), '',
              '- element `%s`, bound eps = %s; arriving magnitude r_e = %s' % (p['element'], g(r['bound']), g(r['baseline'])),
              '- contributions a_e(s): ' + ', '.join('%s %s' % (q, g(a[q])) for q in rank_a),
              '- coupling rows of Xi_e: ' + ('; '.join('%s row over {%s}, rhs %s' % (
                  org[j] if j < len(org) else '?', ', '.join(sorted({own[c] for c, v in enumerate(x) if v != 0})), g(rhs[j]))
                  for j, x in enumerate(R)) or 'none'),
              '- single removals, re-propagated r\': ' + ', '.join('%s %s' % (q, g(rem[q])) for q in rank_w)
              + ('  (**removing %s increases r_e**)' % ', '.join(q for q in rem if rem[q] > r['baseline']) if any(rem[q] > r['baseline'] for q in rem) else ''),
              '- contribution ranking: %s; what-if ranking: %s; %s' % (' > '.join(rank_a), ' > '.join(rank_w),
                  'agree' if rank_a == rank_w else '**disagree** (best by contribution: %s, best by what-if: %s)' % (rank_a[0], rank_w[0])),
              '', '| revision | k | total tightening | re-propagated r\' | resolved | certificate |', '|---|---|---|---|---|---|']
        cj, pc = r['causa_joint'], p['causa_joint']
        if cj.get('status') == 'ok':
            cert = 'certified r_hat %s (candidate %s); dual bound on sum k %s, gap %s, gap>=0 %s; Prop. 1 %s; read-back equal %s' % (
                g(pc.get('rhat_cert')), pc.get('candidate'), g(pc.get('sum_k_upper_bound')), g(pc.get('gap')), pc.get('gap_nonneg'),
                pc.get('prop1_ii'), cj.get('readback_equal'))
            o.append('| CAUSA-joint | %s | %s | %s | %s | %s |' % (kstr(cj['k']), g(cj['cut']), g(cj['value']), cj['resolved'], cert))
        else:
            o.append('| CAUSA-joint | - | - | - | - | %s (%s) |' % (cj.get('status'), pc.get('prop1_ii', '')))
        co, pco = r['coef_joint'], p['coef_joint']
        if co.get('status') == 'ok':
            o.append('| no-constraint ablation (coefficient-joint) | %s | %s | %s | %s | exact optimum gap %s; r_hat re-verified %s |' % (
                kstr(co['k']), g(co['cut']), g(co['value']), co['resolved'], g(pco.get('gap')), pco.get('verified_rhat')))
        else:
            o.append('| no-constraint ablation | - | - | - | - | %s |' % co.get('status'))
        gc = r.get('greedy_contrib') or {}
        if 'cut' in gc:
            k = {q: 0.0 for q in L(gc.get('removed'))}; k[gc['last']] = gc['bisect']['f_lo']
            o.append('| greedy_contrib | %s | %s | %s | %s | none (re-propagation; bisect status %s) |' % (
                kstr(k), g(gc['cut']), g(gc['value']), int(bool(gc['resolved'])), gc['status']))
        else:
            o.append('| greedy_contrib | - | - | - | - | %s |' % gc.get('status'))
        o.append('')
    open(os.path.join(out, 'coupled_fixtures.md'), 'w', encoding='utf-8').write('\n'.join(o) + '\n')
    print('\n'.join(o))


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
