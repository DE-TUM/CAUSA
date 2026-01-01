"""RQ3 figure: per violated multi-source corpus pair (16), the contributions a_e(s) relative to the declared bound eps_e as
one stacked bar (largest first, nonlinear remainder last), log scale, with a tick at the re-propagated arriving
magnitude after removing the largest-contribution source (redesign 2026-10-21; since 2026-10-23 the alternative to the paper's dot plot, make_rq3_attribution_dots.py). Writes figsrc/data/rq3_attribution.csv (the join) and results/rq3_score/figures/attribution_stacked.{pdf,png};
prints the report (sources per pair, sources in other models, share of r_e from the largest source, maximum
model depth between a source and e; segment sums against r_e).

Data (records at icsa2027-eval, copied to results/rq4_adjust/data/a5): the score records <task>_info.jsonl
(element, r_e, a_e(s) per reachable source, a_lambda) and <task>_runs.jsonl (the declared bound eps_e); the
pair set as in figsrc/make_fig_data.py (v2/ and v21/ tasks of rq3_arm1.csv with more than one reachable source).
Model membership and model depth: the subject files (subjects/corpus/data/...), via the task files
eval/common/harness/tasks_original/*.json (file, scenario id).
"""
import csv
import glob
import io
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import causa_style as S  # noqa: E402

ROOT = S.ROOT
sys.path.insert(0, os.path.join(ROOT, 'eval', 'common'))
import causa_root  # noqa: E402

A5 = os.path.join(ROOT, 'results', 'rq4_adjust', 'data', 'a5')
TASKS = os.path.join(ROOT, 'eval', 'common', 'harness', 'tasks_original')
RULE_OPS = {'<=', '>='}
REM, REM_EDGE = '#d9d9d9', '#8c8c8c'   # nonlinear remainder a_e(lambda): light grey, hatched


def nocomment(t):
    return '\n'.join(l for l in t.splitlines() if not l.startswith('#'))


def jl(p):
    return [json.loads(l) for l in open(p, encoding='utf-8') if l.startswith('{')]


def label(task):
    r = task.split('/')[-1]
    return r[2:] if r.startswith('R-') else r


def load():
    a1 = []
    for s in ('subjects', 'v21'):
        a1 += list(csv.DictReader(io.StringIO(nocomment(open(os.path.join(A5, s, 'rq3_arm1.csv'), encoding='utf-8').read()))))
    pairs = sorted({r['task'] for r in a1 if r['task'].startswith(('v2/', 'v21/')) and r['n_R_e'] != '1'})
    info, runs = {}, {}
    for s in ('subjects', 'v21'):
        for f in glob.glob(os.path.join(A5, s, '*_info.jsonl')):
            info.update({j['task']: j for j in jl(f)})
        for f in glob.glob(os.path.join(A5, s, '*_runs.jsonl')):
            runs.update({j['task']: j for j in jl(f)})
    tasks = {}
    for f in glob.glob(os.path.join(TASKS, '*.json')):
        T = json.load(open(f, encoding='utf-8'))
        for t in (T if isinstance(T, list) else [T]):
            tasks[t['id']] = t
    return pairs, info, runs, tasks


def scenario(t):
    raw = json.load(open(causa_root.subject(t['file']), encoding='utf-8'))
    raw = raw if isinstance(raw, list) else [raw]
    return next(s for s in raw if isinstance(s, dict) and s.get('scenario_id') == t['sid'])


def model_graph(sc):
    """symbol -> model name; element id -> symbol; physical edges from -> to (element ids)."""
    sym, mdl = {}, {}
    for m in sc['models']:
        for e in m['elements']:
            sym[e['id']] = e['symbol']
            mdl[e['symbol']] = m['name']
    succ = {}
    for r in sc['consistency_relations']:
        if r['operator'] in RULE_OPS:
            continue
        succ.setdefault(r['from_element_id'], set()).add(r['to_element_id'])
    return sym, mdl, succ


def max_model_depth(src, tgt, sym, mdl, succ):
    """largest number of model changes on any physical path from src to tgt (symbols); None if no path."""
    ids = {v: k for k, v in sym.items()}
    s, t = ids[src], ids[tgt]
    memo = {}

    def go(n, onpath):
        if n == t:
            return 0
        if n in memo:
            return memo[n]
        best = None
        for m in succ.get(n, ()):
            if m in onpath:
                continue
            d = go(m, onpath | {m})
            if d is not None:
                d += int(mdl[sym[m]] != mdl[sym[n]])
                best = d if best is None else max(best, d)
        memo[n] = best
        return best
    return go(s, {s})


def main():
    n = S.palette_arg(sys.argv)
    if n is not None:
        S.set_palette(n)
    S.apply()
    pairs, info, runs, tasks = load()
    rows, rep = [], []
    for t in pairs:
        I, R, T = info[t], runs[t], tasks[t]
        eps = float(R['bound'])
        assert float(T['eps']) == eps, (t, T['eps'], eps)
        sc = scenario(T)
        sym, mdl, succ = model_graph(sc)
        e = I['element']
        srcs = sorted(I['sources'], key=lambda s: -s['a'])
        depth = 0
        for s in srcs:
            same = int(mdl[s['name']] == mdl[e])
            d = max_model_depth(s['name'], e, sym, mdl, succ)
            depth = max(depth, d or 0)
            rows.append(dict(pair=label(t), source=s['name'], model=mdl[s['name']], a_e=repr(s['a']), eps_e=repr(eps), r_e=repr(I['r_e']),
                             same_model=same, model_of_e=mdl[e], model_depth=d, a_lambda=repr(I['a_lambda'])))
        tot = sum(s['a'] for s in srcs)
        rep.append(dict(pair=label(t), task=t, n=len(srcs), other=sum(1 for s in srcs if mdl[s['name']] != mdl[e]),
                        top_share=srcs[0]['a'] / I['r_e'], depth=depth, r_e=I['r_e'], eps=eps, ratio=I['r_e'] / eps,
                        sum_a=tot, dev=abs(tot - I['r_e']) / I['r_e'], nonlinear=I['a_lambda'] > 0))
    out = os.path.join(HERE, 'data', 'rq3_attribution.csv')
    with open(out, 'w', newline='', encoding='utf-8') as f:
        f.write('# RQ3 attribution join: score records at icsa2027-eval (results/rq4_adjust/data/a5/*/_info.jsonl, _runs.jsonl) '
                'and the subject files (model membership, model depth = model changes on the longest physical path source -> e)\n')
        w = csv.DictWriter(f, list(rows[0]), lineterminator='\n'); w.writeheader(); w.writerows(rows)
    # ---------------- figure (redesign 2026-10-21): one stacked bar per pair, contributions a_e(s)/eps_e from the
    # largest to the smallest, then the nonlinear remainder a_e(lambda)/eps_e in grey; colour by model only (the largest
    # contribution in full colour, every further source as a light tint of its colour); log x from 0.05; bound at 1;
    # a dark tick at the re-propagated arriving magnitude after removing the largest-contribution source (runs.jsonl)
    import matplotlib.pyplot as plt
    from matplotlib.lines import Line2D
    from matplotlib.patches import Patch
    X0 = 0.05
    for p in rep:
        R = runs[p['task']]
        rem = {x['source']: float(x['value']) for x in R['removal']}
        top = max(info[p['task']]['sources'], key=lambda s: s['a'])['name']
        p['top'] = top
        p['x_after'] = rem[top] / p['eps']
        p['top_other'] = next(r for r in rows if r['pair'] == p['pair'] and r['source'] == top)['same_model'] == 0
        a_lam = float(info[p['task']]['a_lambda'])
        p['bar_total'] = (p['sum_a'] + (a_lam if p['nonlinear'] else 0.0)) / p['eps']
    order = sorted(rep, key=lambda r: -r['bar_total'])
    fig = plt.figure(figsize=(3.74, 2.95))           # 3.5 in after the tight bounding box
    ax = fig.add_subplot(111)
    hb = 0.70
    for y, p in enumerate(order):
        # option 1 (user, 2026-10-21): remainder first, then the further sources (largest first), the largest last, so
        # the full-colour segment starts at (total - largest): for an affine pair that is where the tick must sit
        segs = sorted([r for r in rows if r['pair'] == p['pair']], key=lambda r: -float(r['a_e']))
        x = 0.0
        parts = []
        if p['nonlinear']:
            parts.append(('rem', float(segs[0]['a_lambda']) / p['eps'], None))
        parts += [('further', float(r['a_e']) / p['eps'], r) for r in segs[1:]]
        parts.append(('largest', float(segs[0]['a_e']) / p['eps'], segs[0]))
        for kind, w_, r in parts:
            if kind == 'largest':
                p['start_largest'] = x
            left = max(x, X0)
            if x + w_ > X0:
                if kind == 'rem':
                    col, ec = REM, REM_EDGE
                else:
                    hue = S.SRC_OWN if r['same_model'] else S.SRC_OTHER
                    col, ec = (hue if kind == 'largest' else S.lighten(hue, 0.6)), 'white'
                ax.barh(y, x + w_ - left, left=left, height=hb, color=col, edgecolor=ec, linewidth=0.3)
            x += w_
        p['bar_end'] = x
        ax.plot([p['x_after']] * 2, [y - hb / 2 - 0.08, y + hb / 2 + 0.08], color=S.INK, linewidth=1.3, solid_capstyle='butt', zorder=5)
    ax.axvline(1.0, color=S.OK, linewidth=1.0, linestyle=(0, (3, 2)), zorder=4)
    ax.text(1.06, -0.75, 'bound', ha='left', va='bottom', fontsize=6.5, color=S.OK)
    ax.set_xscale('log')
    ax.set_xlim(X0, 60)
    ax.set_xticks([0.05, 0.1, 0.2, 0.5, 1, 2, 5, 10, 20, 50])
    ax.set_xticklabels(['0.05', '0.1', '0.2', '0.5', '1', '2', '5', '10', '20', '50'])
    ax.minorticks_off()
    ax.set_yticks(range(len(order)))
    ax.set_yticklabels([p['pair'] for p in order])
    ax.set_ylim(len(order) - 0.5, -0.9)
    ax.tick_params(axis='y', length=0)
    for sp in ('top', 'right'):
        ax.spines[sp].set_visible(False)
    ax.set_xlabel('contributions relative to the bound')
    handles = [Patch(facecolor=S.SRC_OTHER, edgecolor='white', label='largest contribution, another model'),
               Patch(facecolor=S.SRC_OWN, edgecolor='white', label='largest contribution, same model'),
               Patch(facecolor=S.lighten(S.SRC_OTHER, 0.6), edgecolor='white', label='further sources (lighter)'),
               Patch(facecolor=REM, edgecolor=REM_EDGE, linewidth=0.3, label='nonlinear remainder'),
               Line2D([], [], color=S.INK, marker='|', markersize=6, markeredgewidth=1.3, linestyle='none',
                      label='after removing the largest')]
    fig.legend(handles=handles, loc='lower center', ncol=2, bbox_to_anchor=(0.5, -0.01), handlelength=1.2, columnspacing=0.9)
    fig.subplots_adjust(bottom=0.29, left=0.20, right=0.97, top=0.97)
    paths = S.save(fig, S.out_name(os.path.join(ROOT, 'results', 'rq3_score', 'figures', 'attribution_stacked')))
    for p in order:
        p['tick'] = p['x_after']
    # ---------------- report
    print('figure: largest contribution in another model on %d of %d pairs; tick (after removing the largest) left of 1 on %d; '
          'longest bar %s = %.4f x the bound' % (sum(p['top_other'] for p in order), len(order),
          sum(p['x_after'] < 1 for p in order), order[0]['pair'], order[0]['bar_total']))
    for p in order:
        print('  %-8s bar %.4f  after removing %-13s %.4f  other model %s' % (p['pair'], p['bar_total'], p['top'], p['x_after'], p['top_other']))
    aff = [p for p in order if not p['nonlinear']]
    off = [abs(p['x_after'] - p['start_largest']) / p['start_largest'] for p in aff]
    print('option 1: tick vs start of the full-colour segment (both relative to the bound); affine pairs %d, max relative '
          'offset %.3e (%s)' % (len(aff), max(off), aff[off.index(max(off))]['pair']))
    for p in order:
        print('  %-8s start of largest %.6f  tick %.6f  offset %+.6f (%+.3e relative)%s' % (
            p['pair'], p['start_largest'], p['x_after'], p['x_after'] - p['start_largest'],
            (p['x_after'] - p['start_largest']) / p['start_largest'], '  NONLINEAR' if p['nonlinear'] else ''))
    print('pair        sources  other_models  top_share  max_model_depth  r_e/eps   sum_a/r_e-1')
    for p in order:
        print('%-11s %5d %10d %13.4f %12d %13.4f   %s' % (p['pair'], p['n'], p['other'], p['top_share'], p['depth'], p['ratio'],
                                                       ('%.3e' % (p['sum_a'] / p['r_e'] - 1))))
    print('segment shares a_e(s)/r_e in %, bar order (A = model of e, B = another model, rem = a_e(lambda)):')
    for p in order:
        segs = [r for r in rows if r['pair'] == p['pair']]
        sh = ['%s %.2f' % ('A' if r['same_model'] else 'B', 100 * float(r['a_e']) / p['r_e']) for r in segs]
        if p['nonlinear']:
            sh.append('rem %.2f' % (100 * float(segs[0]['a_lambda']) / p['r_e']))
        print('  %-8s after/eps %6.2f | %s' % (p['pair'], p['tick'], ', '.join(sh)))
    aff = [p for p in rep if not p['nonlinear']]
    print('affine pairs: %d; max |sum a_e(s) - r_e| / r_e = %.3e' % (len(aff), max(p['dev'] for p in aff)))
    for p in rep:
        if p['nonlinear']:
            al = info[p['task']]['a_lambda']
            print('%s (nonlinear): sum a_e(s) = %r, a_e(lambda) = %r, r_e = %r; sum a_e(s) + a_e(lambda) - r_e = %.3e (relative)'
                  % (p['pair'], p['sum_a'], al, p['r_e'], (p['sum_a'] + al - p['r_e']) / p['r_e']))
            print('%s: r_e/eps_e = %.4f; bar ends at %.4f %% of r_e; remainder share of the bar = %.4f, contributions %.4f'
                  % (p['pair'], p['ratio'], p['bar_end'], al / (p['sum_a'] + al), p['sum_a'] / (p['sum_a'] + al)))
    print('bars: %d; max |bar end / (r_e/eps) - 1| = %.3e' % (len(order), max(abs(p['bar_end'] / (p['r_e'] / p['eps']) - 1) for p in order)))
    print('wrote', out, *paths)


if __name__ == '__main__':
    main()
