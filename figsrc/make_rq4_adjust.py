"""RQ4 figures, single column (3.5 in): adjust_ut, the UncertainTree revision landscape for the 2 mm rule (left)
and the 4 mm rule (right) as r_hat_e(k)/eps_e with a shared colour bar; adjust_corpus, a heatmap (pairs x strategies)
of the joint tightening on the corpus relative to CAUSA, log scale 1-6, five strategies. Writes results/rq4_adjust/figures/adjust_ut.{pdf,png} and adjust_corpus.{pdf,png} and
prints the checks and the report (ratio per pair and strategy, empty cells and why).

UncertainTree: results/rq4_adjust/data/ut/landscape_{grid,boundaries,points}.csv (A11). Before drawing: the grid
must equal 5 k_caliper + 3 k_disc at every point (exact rationals of the recorded k), and the two least-tightening
points must equal CAUSA-joint's certified k in results/rq4_adjust/data/a5/ut/ut_ov_plan.json. The best single
removal and the uniform tightenings come from the same A5 UT records (rq3_arm1.csv choice and r_after;
ut_ov_runs.jsonl tighten_all f_lo).
Corpus: joint-arm records at icsa2027-eval (results/rq4_adjust/data/a5/{subjects,v21}/rq3_arm2.csv): total
tightening of CAUSA without constraints (coef_joint), greedy by contribution, tighten all uniformly, greedy largest
band and exhaustive search, divided by
CAUSA's (causa_joint), on the pairs every strategy of Table III decides (status ok or non_monotone); pair order
as the RQ3 figure (r_e / eps_e descending). Cross-checked against figsrc/data/rq2_rel.csv.
"""
import csv
import io
import json
import os
import sys
from fractions import Fraction as Fr

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import causa_style as S  # noqa: E402

ROOT = S.ROOT
UT = os.path.join(ROOT, 'results', 'rq4_adjust', 'data', 'ut')
A5 = os.path.join(ROOT, 'results', 'rq4_adjust', 'data', 'a5')
DEC = ('ok', 'non_monotone')
STRATS = ['causa_joint', 'coef_joint', 'greedy_contrib', 'tighten_all', 'greedy_largest_band', 'exhaustive']


def rows(p):
    t = open(p, encoding='utf-8').read()
    return list(csv.DictReader(io.StringIO('\n'.join(l for l in t.splitlines() if not l.startswith('#')))))


def jl(p):
    return [json.loads(l) for l in open(p, encoding='utf-8') if l.startswith('{')]


def label(task):
    r = task.split('/')[-1]
    return r[2:] if r.startswith('R-') else r


def checks():
    G = rows(os.path.join(UT, 'landscape_grid.csv'))
    assert len(G) == 101 * 101
    bad = [g for g in G if float(5 * Fr(float(g['k_caliper'])) + 3 * Fr(float(g['k_disc']))) != float(g['r_hat'])]
    print('check grid: %d points, r_hat = 5 k_caliper + 3 k_disc at all: %s' % (len(G), not bad))
    assert not bad
    plan = {t['id']: t for t in json.load(open(os.path.join(A5, 'ut', 'ut_ov_plan.json')))['tasks']}
    P = rows(os.path.join(UT, 'landscape_points.csv'))
    opt = {}
    for p in P:
        if p['kind'] != 'least_tightening':
            continue
        k = plan['utree/cps4/' + p['rule']]['causa_joint']['k']
        ok = float(p['k_caliper']) == k['caliper_x'] and float(p['k_disc']) == k['d_disc']
        print('check optimum %s: (%s, %s) = certified %s: %s' % (p['rule'], p['k_caliper'], p['k_disc'], k, ok))
        assert ok
        opt[p['rule']] = (float(p['k_caliper']), float(p['k_disc']))
    a1 = rows(os.path.join(A5, 'ut', 'rq3_arm1.csv'))
    single = [r for r in a1 if r['strategy'] == 'causa']
    assert {r['choice'] for r in single} == {'caliper_x'}, single
    runs = {j['task']: j for j in jl(os.path.join(A5, 'ut', 'ut_ov_runs.jsonl'))}
    uni = [runs[t]['tighten_all']['f_lo'] for t in ('utree/cps4/UT-OV-1', 'utree/cps4/UT-OV-2')]
    print('check single removal: CAUSA removes caliper_x for both rules -> (0, 1), r_after %s' % sorted({r['r_after'] for r in single}))
    print('check uniform tightening: f = %s (UT-OV-1, UT-OV-2)' % uni)
    B = rows(os.path.join(UT, 'landscape_boundaries.csv'))
    bnd = {}
    for b in B:
        bnd.setdefault(b['rule'], []).append((float(b['k_caliper']), float(b['k_disc'])))
    return G, opt, uni, bnd


def joint():
    a2 = []
    for s in ('subjects', 'v21'):
        a2 += rows(os.path.join(A5, s, 'rq3_arm2.csv'))
    A = {(r['task'], r['strategy']): r for r in a2}
    tasks = sorted({r['task'] for r in a2 if r['task'].startswith(('v2/', 'v21/'))})
    a1 = []
    for s in ('subjects', 'v21'):
        a1 += rows(os.path.join(A5, s, 'rq3_arm1.csv'))
    multi = {r['task'] for r in a1 if r['n_R_e'] != '1'}
    tasks = [t for t in tasks if t in multi]

    def cut(t, s):
        r = A.get((t, s))
        return float(r['cut']) if r and r['status'] in DEC and r['cut'] not in ('', None) else None
    every = [t for t in tasks if all(cut(t, s) is not None for s in STRATS)]
    left = {t: [s for s in STRATS if cut(t, s) is None] for t in tasks if t not in every}
    why = {t: ['%s: status %s' % (s, (A.get((t, s)) or {}).get('status', 'no row')) for s in v] for t, v in left.items()}
    att = rows(os.path.join(HERE, 'data', 'rq3_attribution.csv'))
    ratio = {}
    for r in att:
        ratio[r['pair']] = float(r['r_e']) / float(r['eps_e'])
    order = sorted(every, key=lambda t: -ratio[label(t)])
    R = {t: {s: cut(t, s) / cut(t, 'causa_joint') for s, _ in CORPUS_COLS} for t in order}
    rel = [l for l in open(os.path.join(HERE, 'data', 'rq2_rel.csv'), encoding='utf-8').read().splitlines() if not l.startswith('#')]
    ref = {r['pair']: r for r in csv.DictReader(io.StringIO('\n'.join(rel)), delimiter=' ')}
    for t in order:
        for s, k in (('coef_joint', 'coefficient'), ('tighten_all', 'tightenall'), ('greedy_largest_band', 'greedy'), ('exhaustive', 'exhaustive')):
            assert abs(R[t][s] - float(ref[label(t)][k])) < 1e-12, (t, s, R[t][s], ref[label(t)][k])
    print('check heatmap: %d pairs decided by all six strategies; ratios of 4 of the 5 columns equal to figsrc/data/rq2_rel.csv '
          '(greedy by contribution has no ratio column there)' % len(order))
    return order, R, why




def ut_figure(G, opt, uni, bnd):
    """adjust_ut (redesign 2026-10-21): two panels side by side with a shared y axis (strict rule 2 mm left, lenient
    4 mm right), background r_hat_e(k)/eps_e on the (k_caliper, k_disc) grid, range 0 to 2, dashed boundary
    r_hat_e = eps_e, the caliper-fixed line at k_caliper = 1, the declared point, CAUSA's least-tightening optimum (labelled)
    and the best single removal; one legend line below. UNI (uniform tightening) is checked in main() and not drawn."""
    import matplotlib.pyplot as plt
    from matplotlib.colors import LinearSegmentedColormap, TwoSlopeNorm
    from matplotlib.lines import Line2D
    import numpy as np

    cmap = LinearSegmentedColormap.from_list('causa_okviol', list(zip([0, 1 / 6, 1 / 3, 0.5, 2 / 3, 5 / 6, 1], S.UT_MAP)))
    norm = TwoSlopeNorm(vmin=0, vcenter=1, vmax=2)
    n = 101
    Z = np.zeros((n, n))
    for g in G:
        Z[int(g['j']), int(g['i'])] = float(g['r_hat'])
    W, H = 3.5, 1.9
    s, y0, gap = 1.18, 0.50, 0.10                 # panel side, bottom, gap between panels (inches); no colour bar
    x0 = (W - 2 * s - gap) / 2 + 0.10              # centred, shifted right by the k_disc label
    fig = plt.figure(figsize=(W, H))
    axs = [fig.add_axes([x0 / W, y0 / H, s / W, s / H]), fig.add_axes([(x0 + s + gap) / W, y0 / H, s / W, s / H])]
    mk = dict(clip_on=False, zorder=6, linestyle='none')
    title = {'UT-OV-1': r'strict: $\varepsilon = 2$ mm', 'UT-OV-2': r'lenient: $\varepsilon = 4$ mm'}
    opt_lab = {'UT-OV-1': ('(0, 2/3)', (5, 0), 'left', 'center'), 'UT-OV-2': ('(0.2, 1)', (0, -6), 'center', 'top')}
    for ax, (rule, eps) in zip(axs, (('UT-OV-1', 2.0), ('UT-OV-2', 4.0))):
        im = ax.imshow(Z / eps, origin='lower', extent=(0, 1, 0, 1), cmap=cmap, norm=norm, interpolation='bilinear', aspect='equal')
        b = sorted(bnd[rule])
        ax.plot([q[0] for q in b], [q[1] for q in b], color=S.INK, linewidth=1.0, linestyle=(0, (3.5, 2)), zorder=4)
        ax.plot([1, 1], [0, 1], color=S.INK, linewidth=1.2, solid_capstyle='butt', zorder=4, clip_on=False)
        ax.text(0.955, 0.45, 'caliper fixed', rotation=90, ha='right', va='center', fontsize=5.8, color=S.INK, zorder=5,
                bbox=dict(boxstyle='round,pad=0.10', facecolor='white', edgecolor='none', alpha=0.8))
        ax.text(0.03, 0.03, 'rule\nmet', ha='left', va='bottom', fontsize=6, fontweight='bold', color='white', zorder=5,
                linespacing=0.95)
        ax.plot(1, 1, marker='*', markersize=7.5, color='white', markeredgecolor=S.INK, markeredgewidth=0.5, **mk)
        ax.plot(0, 1, marker='s', markersize=4.2, markerfacecolor='white', markeredgecolor=S.INK, markeredgewidth=0.7, **mk)
        ax.plot(*opt[rule], marker='o', markersize=4.4, color=S.INK, markeredgecolor='white', markeredgewidth=0.5, **mk)
        lab, off, ha, va = opt_lab[rule]
        ax.annotate(lab, opt[rule], xytext=off, textcoords='offset points', ha=ha, va=va, fontsize=6, color=S.INK, zorder=7,
                    bbox=dict(boxstyle='round,pad=0.10', facecolor='white', edgecolor='none', alpha=0.8))
        ax.set_xlim(-0.04, 1.04); ax.set_ylim(-0.04, 1.04)
        ax.set_xticks([0, 0.5, 1]); ax.set_yticks([0, 0.5, 1])
        ax.set_xticklabels(['0', '0.5', '1']); ax.set_yticklabels(['0', '0.5', '1'])
        for sp in ax.spines.values():
            sp.set_visible(False)
        ax.set_xlabel(r'$k_{\mathrm{caliper}}$', labelpad=1.0)
        ax.set_title(title[rule], fontsize=7.5, pad=2.5)
    axs[0].set_ylabel(r'$k_{\mathrm{disc}}$', labelpad=1.0)
    axs[1].tick_params(labelleft=False)
    H_ = [Line2D([], [], marker='*', markersize=6.5, color='white', markeredgecolor=S.INK, markeredgewidth=0.5, linestyle='none', label='declared'),
          Line2D([], [], marker='o', markersize=4.2, color=S.INK, markeredgecolor='white', markeredgewidth=0.5, linestyle='none',
                 label='least total tightening'),
          Line2D([], [], marker='s', markersize=4.0, markerfacecolor='white', markeredgecolor=S.INK, markeredgewidth=0.7, linestyle='none',
                 label='best single removal (meets only the lenient rule)')]
    fig.legend(handles=H_, loc='lower center', ncol=3, bbox_to_anchor=(0.5, 0.0), handlelength=0.9, handletextpad=0.3,
               columnspacing=0.8, borderaxespad=0.1, fontsize=6)
    return S.save(fig, S.out_name(os.path.join(ROOT, 'results', 'rq4_adjust', 'figures', 'adjust_ut')))


CORPUS_COLS = (('coef_joint', 'CAUSA w/o\nconstraints'), ('greedy_contrib', 'greedy by\ncontribution'),
               ('tighten_all', 'tighten all\nuniformly'), ('greedy_largest_band', 'greedy\nlargest band'),
               ('exhaustive', 'exhaustive\nsearch'))
NA = '#E6E6E6'     # strategy not applicable or undecided on the pair


def darken(hex_colour, t):
    """mix HEX_COLOUR with black by fraction t."""
    h = hex_colour.lstrip('#')
    return tuple(int(h[i:i + 2], 16) / 255 * (1 - t) for i in (0, 2, 4))


def contrast(c1, c2):
    """WCAG 2 contrast ratio of two RGB(A) colours in [0, 1]."""
    def lum(c):
        lin = [v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in c[:3]]
        return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]
    a, b = sorted((lum(c1), lum(c2)), reverse=True)
    return (a + 0.05) / (b + 0.05)


def corpus_figure(order, R, lib=None):
    """adjust_corpus: heatmap of the total tightening relative to CAUSA, pairs x strategies, log scale 1-6.
    lib: optional {strategy: ratio or None}, the LibraryCorpus library aggregate drawn as one more row below a thin rule."""
    import matplotlib.pyplot as plt
    from matplotlib.colors import LinearSegmentedColormap, LogNorm, to_rgb
    from matplotlib.patches import Rectangle

    if S.PALETTE is None:
        cmap = LinearSegmentedColormap.from_list('causa_neutral', list(zip([0, 1 / 3, 2 / 3, 1], ['#F6F4F2', '#C9CED6', S.MUTED, S.INK])))
    else:                                           # palette n: white at 1 to VIOL darkened by 30 % at vmax
        cmap = LinearSegmentedColormap.from_list('causa_viol_ramp', ['#FFFFFF', darken(S.VIOL, 0.3)])
    vmax = max([6.0] + [v for t in order for v in R[t].values() if v is not None])   # extended if a ratio exceeds 6
    norm = LogNorm(vmin=1, vmax=vmax, clip=True)    # 17 of 65 cells lie below 1 by at most 1.2e-6 (LP tolerance); drawn at 1
    n, m = len(order), len(CORPUS_COLS)
    W, H = 3.5, 2.9
    x0, cw, top, rh = 0.50, 0.518, 0.36, 0.20         # row labels, cell width, column labels, row height (inches)
    rows, labels = [R[t] for t in order], [label(t) for t in order]
    if lib is not None:                             # one more row; the corpus rows keep their place
        rows.append(lib); labels.append('Library'); n += 1; H += rh
    y0 = H - top - n * rh
    cb_gap, cb_w = 0.10, 0.07
    fig = plt.figure(figsize=(W, H))
    ax = fig.add_axes([x0 / W, y0 / H, m * cw / W, n * rh / H])
    cax = fig.add_axes([(x0 + m * cw + cb_gap) / W, y0 / H, cb_w / W, n * rh / H])
    na = []
    for i, (Ri, lab) in enumerate(zip(rows, labels)):
        for j, (k, _) in enumerate(CORPUS_COLS):
            v = Ri.get(k)
            if v is None:
                na.append((lab, k))
            fc = NA if v is None else cmap(norm(v))
            ax.add_patch(Rectangle((j, i), 1, 1, facecolor=fc, edgecolor='white', linewidth=1.2))   # 2 x 0.6 pt = 1.2 pt gap
            if S.PALETTE is None:
                tc = 'white' if v is not None and v >= 3 else S.INK
            else:                                   # black, white where black would fall below 4.5:1 (WCAG)
                tc = 'white' if contrast(to_rgb(fc), (0, 0, 0)) < 4.5 else 'black'
            ax.text(j + 0.5, i + 0.5, 'n/a' if v is None else '%.2f' % v, ha='center', va='center', fontsize=6.3,
                    color=tc)
    ax.set_xlim(0, m); ax.set_ylim(n, 0)
    if lib is not None:                             # thin rule between the corpus pairs and the library row
        ax.plot([0, m], [n - 1, n - 1], color=S.INK, linewidth=0.5, clip_on=False, zorder=5)
    for sp in ax.spines.values():
        sp.set_visible(False)
    ax.xaxis.tick_top()
    ax.set_xticks([j + 0.5 for j in range(m)]); ax.set_xticklabels([c for _, c in CORPUS_COLS], linespacing=1.0)
    ax.set_yticks([i + 0.5 for i in range(n)]); ax.set_yticklabels(labels)
    ax.tick_params(length=0, pad=2)
    cb = fig.colorbar(plt.cm.ScalarMappable(norm=norm, cmap=cmap), cax=cax)
    cb.ax.minorticks_off()
    tk = list(range(1, int(vmax) + 1))
    cb.set_ticks(tk); cb.set_ticklabels(['%d×' % i for i in tk])
    cb.outline.set_visible(False)
    cb.ax.tick_params(width=0.5, length=2.0, labelsize=6.5)
    cb.set_label('tightening relative to CAUSA', fontsize=8, labelpad=3)
    return S.save(fig, S.out_name(os.path.join(ROOT, 'results', 'rq4_adjust', 'figures', 'adjust_corpus'))), na, vmax


def main():
    n = S.palette_arg(sys.argv)
    if n is not None:
        S.set_palette(n)
    S.apply()
    G, opt, uni, bnd = checks()
    order, R, why = joint()
    p1 = ut_figure(G, opt, uni, bnd)
    lib = None
    if '--library' in sys.argv:                     # LibraryCorpus library aggregate (figsrc/data/library_adjust.csv)
        lib = {r['strategy']: (float(r['ratio_to_causa']) if r['ratio_to_causa'] else None)
               for r in csv.DictReader(l for l in open(os.path.join(HERE, 'data', 'library_adjust.csv'), encoding='utf-8') if not l.startswith('#'))}
    p2, na, vmax = corpus_figure(order, R, lib)
    print('\npair       ' + ''.join('%14s' % k[:13] for k, _ in CORPUS_COLS))
    for t in order:
        print('%-10s ' % label(t) + ''.join('%14s' % ('n/a' if R[t][k] is None else '%.4f' % R[t][k]) for k, _ in CORPUS_COLS))
    print('colour scale: 1 to %g%s' % (vmax, '' if vmax == 6 else ' (extended)'))
    vals = [R[t][k] for t in order for k, _ in CORPUS_COLS if R[t][k] is not None]
    print('cell values: min %.4f, max %.4f; outside [1, 6]: %d of %d' % (min(vals), max(vals), sum(not 1 <= v <= 6 for v in vals), len(vals)))
    print('n/a cells among the %d x %d: %s' % (len(order), len(CORPUS_COLS), na or 'none'))
    for t, w in why.items():
        print('not plotted: %s (%s)' % (label(t), '; '.join(w)))
    print('wrote', *p1, *p2)


if __name__ == '__main__':
    main()
