"""A5 item 3 (pre-registered cde7c70): one table that reconciles the counts of Sec. 5, from stamped
outputs only.

Sections:
- RQ1: 18 violated corpus pairs -> 16 compared (the single-source pairs dropped, named).
- RQ2: which multi-source pairs each joint strategy decides (A5 run); the CAUSA set and the common
  set; the drops per strategy with their status.
- revisions: the 87 reported revisions on corpus v2.1 + CoCoME per strategy and subject (A4b audit,
  results_v21/prop1/prop1_verdicts.csv), the UncertainTree revisions (A5 run; Proposition 1
  checked here with the same prop1 code), and the split into both Proposition 1 conditions
  (i) and (ii) versus row condition (i) only (remainder held: CoCoME RT, R-WIND-1).
- certification: per quantity class, how it is established.
- re-propagation: the decided CAUSA-joint revisions whose re-propagated r' is compared with
  r_hat (A5 run), and the largest |r' - r_hat|.

usage: python accounting.py <results/a5> <repository root> <out dir>
  writes accounting.csv and accounting.tex
"""
import csv
import glob
import json
import os
import sys
from collections import Counter, defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', 'common'))
sys.path.insert(0, os.path.join(HERE, '..', '..', '..', 'approach', 'adjust'))
from prov import nocomment, stamp_line  # noqa: E402
import prop1  # noqa: E402
from prop1_audit import rq3_revisions  # noqa: E402

STRATS = ['causa_joint', 'coef_joint', 'tighten_all', 'greedy', 'greedy_contrib', 'exhaustive']
LABEL = {'causa_joint': 'CAUSA-joint', 'coef_joint': 'coefficient-joint (ablation)', 'tighten_all': 'tighten-all',
         'greedy': 'greedy largest band', 'greedy_contrib': 'greedy by contribution', 'exhaustive': 'exhaustive search'}


def L(x):
    return x if isinstance(x, list) else ([] if x is None else [x])


def jl(f):
    return [json.loads(x) for x in nocomment(open(f, encoding='utf-8')) if x.strip()]


def rows_csv(f):
    return list(csv.DictReader(nocomment(open(f, encoding='utf-8'))))


def main(a5, root, out):
    runs, info, plan, srcs = {}, {}, {}, []
    for f in sorted(glob.glob(os.path.join(a5, '*', '*_runs.jsonl'))):
        srcs.append(f)
        for r in jl(f):
            runs[r['task']] = r
        for r in jl(f.replace('_runs.jsonl', '_info.jsonl')):
            info[r['task']] = r
        d = json.load(open(f.replace('_runs.jsonl', '_plan.json'), encoding='utf-8'))
        for t in L(d['tasks'] if isinstance(d, dict) else d):
            plan[t['id']] = t
    out_rows = []

    def add(section, item, value, detail=''):
        out_rows.append(dict(section=section, item=item, value=value, detail=detail))

    # ---------------- RQ1
    corpus = sorted(t for t in runs if t.startswith(('v2/', 'v21/')))
    single = [t for t in corpus if len(L(plan[t]['R_e'])) == 1]
    multi = [t for t in corpus if t not in single]
    add('RQ1', 'violated corpus pairs', len(corpus), ' '.join(t.split('/')[-1] for t in corpus))
    add('RQ1', 'dropped: single reachable source', len(single),
        '; '.join('%s (|R_e| = 1, source %s)' % (t.split('/')[-1], L(plan[t]['R_e'])[0]) for t in single))
    add('RQ1', 'compared (multi-source)', len(multi), ' '.join(t.split('/')[-1] for t in multi))
    # ---------------- RQ2
    dec = {}
    for s in STRATS:
        ok = [t for t in multi if (runs[t].get(s) or {}).get('status') in ('ok', 'non_monotone')]
        drop = [t for t in multi if t not in ok]
        dec[s] = set(ok)
        add('RQ2', 'decided by %s' % LABEL[s], len(ok),
            'not decided: ' + ('; '.join('%s (%s)' % (t.split('/')[-1], (runs[t].get(s) or {}).get('status')) for t in drop) or '-'))
    common = set.intersection(*(dec[s] for s in ('causa_joint', 'coef_joint', 'tighten_all', 'greedy')))
    add('RQ2', 'common set (CAUSA-joint, ablation, tighten-all, greedy largest band)', len(common),
        ' '.join(sorted(t.split('/')[-1] for t in common)))
    add('RQ2', 'decided by CAUSA-joint but outside the common set', len(dec['causa_joint'] - common),
        ' '.join(sorted(t.split('/')[-1] for t in dec['causa_joint'] - common)))
    # ---------------- revisions (A4b audit) + UncertainTree
    V = rows_csv(os.path.join(root, 'results', 'rq4_adjust', 'data', 'prop1', 'prop1_verdicts.csv'))
    sel = [x for x in V if x.get('mode') == 'revision' and (x['subject'].startswith('v21/') or x['subject'] == 'cocome')
           and x['source'] != 'fixtures_runs.jsonl'
           and not (x['source'] == 'v21_runs.jsonl' and x['verdict'].startswith('v21/robot_welding/R-ROB-2'))]
    held = {'cocome/RT', 'v21/wind_turbine/R-WIND-1'}
    cnt = Counter(); both = Counter(); only_i = defaultdict(list)
    for x in sel:
        t, s = x['verdict'].split(' ', 1); s = s.split(':')[0]
        subj = 'CoCoME' if x['subject'] == 'cocome' else 'corpus v2.1'
        cnt[(s, subj)] += 1
        if x['prop1_ii'] == 'pass' and t not in held:
            both[(s, subj)] += 1
        elif x['prop1_ii'] == 'pass':
            only_i[(s, subj)].append(t.split('/')[-1])
    for t in sorted(x for x in runs if x.startswith('utree/')):        # UncertainTree, checked here
        for s, before, k in rq3_revisions(plan[t], runs[t]):
            s = s.split(':')[0]
            cnt[(s, 'UncertainTree')] += 1
            lam = any(prop1.is_lambda(o) and gi != 0 for o, gi in zip(L(info[t]['sys']['owner']), L(info[t]['sys']['g'])))
            if not prop1.check_revision(info[t]['sys'], k) and not lam:
                both[(s, 'UncertainTree')] += 1
    for (s, subj), n in sorted(cnt.items()):
        add('revisions', '%s, %s' % (s, subj), n, 'both Prop. 1 conditions: %d; row condition (i) only: %d%s' % (
            both[(s, subj)], n - both[(s, subj)],
            (' (' + ' '.join(sorted(set(only_i[(s, subj)]))) + ': remainder held)') if only_i.get((s, subj)) else ''))
    tot = sum(n for (s, subj), n in cnt.items() if subj != 'UncertainTree')
    tb = sum(n for (s, subj), n in both.items() if subj != 'UncertainTree')
    add('revisions', 'total corpus v2.1 + CoCoME', tot, 'both conditions %d, row condition (i) only %d (CoCoME RT, R-WIND-1)' % (tb, tot - tb))
    ut = sum(n for (s, subj), n in cnt.items() if subj == 'UncertainTree')
    add('revisions', 'total UncertainTree (rules declared by us)', ut,
        'both conditions %d' % sum(n for (s, subj), n in both.items() if subj == 'UncertainTree'))
    # ---------------- certification classes
    C = [('delivered widths r_e (D_e programs)', 'exact', 'exact rational dual bound, outward-rounded, per exported program (2,284 programs incl. contributions; v2.1 export 328); width-0 programs by directed counterexample search'),
         ('contributions a_e(s), a_e(lambda)', 'exact', 'same check as the delivered widths (attribution programs)'),
         ('linearisation remainders (nonlinear relations)', '128-bit interval', 'Arb ball/interval arithmetic at 128 bits, remainder inflated by 1e-12 relative (96 of 96; v2.1 2 of 2)'),
         ('CAUSA-joint and coefficient-joint revisions', 'exact', 'certified r_hat(k*) <= eps in rationals (interior point, A3 retry, or boundary); dual upper bound on the optimum (gap delta); Proposition 1 (A4b-A4d); re-propagated r\' compared'),
         ('CAUSA single-source secondary', 'exact', 'as CAUSA-joint for one source; gated by Proposition 1 (A4d)'),
         ('unrealizability verdicts', 'exact', 'Farkas/Motzkin certificate in rationals, generic = reduced form; CoCoME 6 further checks'),
         ('single removals (what-if), tighten-all, greedy (band, contribution), exhaustive search', 'floating point', 'resolved = re-propagated r\' <= eps in doubles, no tolerance; not certified'),
         ('rule-set audit (contradiction, redundancy)', 'exact', 'certificate verified in exact arithmetic, unverified -> undecided (rule-audit / audit-v21 implementation; taken from that branch, not re-checked here)')]
    for q, how, detail in C:
        add('certification', q, how, detail)
    # ---------------- re-propagation of the CAUSA revisions
    cj = [(t, runs[t]['causa_joint']) for t in corpus if (runs[t].get('causa_joint') or {}).get('status') == 'ok']
    mx = max(cj, key=lambda x: abs(x[1]['value_minus_rhat']))
    add('re-propagation', 'decided CAUSA-joint revisions on the corpus, each re-propagated and compared with r_hat', len(cj),
        '%d multi-source + %d single-source (%s); max |r\' - r_hat| = %.2g (%s), all read-back equal: %s' % (
            len([t for t, _ in cj if t in multi]), len([t for t, _ in cj if t in single]),
            ' '.join(t.split('/')[-1] for t, _ in cj if t in single), abs(mx[1]['value_minus_rhat']), mx[0].split('/')[-1],
            all(c.get('readback_equal') for _, c in cj)))
    # ---------------- write
    st = stamp_line(srcs + [os.path.join(root, 'results', 'rq4_adjust', 'data', 'prop1', 'prop1_verdicts.csv')], 'eval_fix/a5/accounting.py')
    with open(os.path.join(out, 'accounting.csv'), 'w', newline='', encoding='utf-8') as fh:
        fh.write(st)
        w = csv.DictWriter(fh, ['section', 'item', 'value', 'detail']); w.writeheader(); w.writerows(out_rows)
    esc = lambda x: str(x).replace('&', '\\&').replace('%', '\\%').replace('_', '\\_').replace('#', '\\#')   # noqa: E731
    tex = ['%% ' + st.strip().lstrip('# '), '\\begin{tabular}{@{}p{0.16\\linewidth}p{0.34\\linewidth}rp{0.38\\linewidth}@{}}',
           '\\toprule', 'Section & Item & Value & Detail \\\\', '\\midrule']
    last = None
    for x in out_rows:
        if last is not None and x['section'] != last:
            tex.append('\\midrule')
        tex.append('%s & %s & %s & %s \\\\' % (esc(x['section'] if x['section'] != last else ''), esc(x['item']), esc(x['value']), esc(x['detail'])))
        last = x['section']
    tex += ['\\bottomrule', '\\end{tabular}']
    open(os.path.join(out, 'accounting.tex'), 'w', encoding='utf-8').write('\n'.join(tex) + '\n')
    for x in out_rows:
        print('%-15s %-70s %-16s %s' % (x['section'], x['item'][:70], x['value'], x['detail'][:150]))


if __name__ == '__main__':
    main(*sys.argv[1:4])
