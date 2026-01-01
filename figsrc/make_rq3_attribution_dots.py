"""RQ3 figure (paper Fig. 5): per violated multi-source corpus pair (16), one row with one dot per source contribution
a_e(s)/eps_e (the largest one larger and coloured by whether the source lies in the model of e; further sources mid
grey), the nonlinear remainder a_e(lambda)/eps_e as a grey diamond (drawn, not in the legend), the propagated radius
r_e/eps_e as an open circle, the bound at 1 with the region left of it shaded, and a black square at the re-propagated
radius after removing the largest-contribution source, joined to r_e by a grey segment. Log axis; values below 0.01 of
the bound are drawn at the left edge. Legend below in 2 rows x 3 columns (otherwise the layout of the paper's
attribution_dots_log; user 2026-11-02). Same data and pair set as make_rq3_attribution.py (imported; nothing is rewritten). Writes
results/rq3_score/figures/attribution.{pdf,png} (palette suffix with --palette).
usage: python -B figsrc/make_rq3_attribution_dots.py [--palette P<k>]"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import causa_style as S  # noqa: E402
import make_rq3_attribution as B  # noqa: E402

REM, REM_EDGE = B.REM, B.REM_EDGE
CLIP = 0.01                                  # values below are drawn at the left edge
FURTHER = '#9A9A9A'                          # further sources: neutral mid grey
AFTER, SEGMENT = 'black', '#8C8C8C'          # after removing the largest: filled square, grey segment from r_e
SHADE = '#F2F2F2'                            # x < 1: within the bound


def data():
    pairs, info, runs, tasks = B.load()
    out = []
    for t in pairs:
        I, R, T = info[t], runs[t], tasks[t]
        eps = float(R['bound'])
        sym, mdl, succ = B.model_graph(B.scenario(T))
        e = I['element']
        srcs = sorted(I['sources'], key=lambda s: -s['a'])
        rem = {x['source']: float(x['value']) for x in R['removal']}
        out.append(dict(pair=B.label(t), eps=eps, r=I['r_e'] / eps, lam=float(I['a_lambda']) / eps,
                        dots=[(s['a'] / eps, mdl[s['name']] == mdl[e], i == 0) for i, s in enumerate(srcs)],
                        after=rem[srcs[0]['name']] / eps))
    return sorted(out, key=lambda p: -p['r'])


def draw(rows):
    import matplotlib.pyplot as plt
    from matplotlib.lines import Line2D
    fig = plt.figure(figsize=(3.74, 2.82))
    ax = fig.add_subplot(111)
    ax.axvspan(CLIP, 1.0, facecolor=SHADE, edgecolor='none', zorder=-2)     # within the bound
    for y, p in enumerate(rows):
        xs = [max(d[0], CLIP) for d in p['dots']] + ([p['lam']] if p['lam'] > 0 else []) + [p['r'], p['after']]
        ax.plot([min(xs), max(xs)], [y, y], color=S.lighten(S.INK, 0.8), linewidth=0.5, zorder=1)
        # the reduction by removing the largest source: a segment from r_e to the re-propagated value
        ax.plot([p['after'], p['r']], [y, y], color=SEGMENT, linewidth=0.9, solid_capstyle='butt', zorder=1.5)
        for a, same, top in p['dots']:
            # blue/orange only for the largest contribution (another model / same model); further sources grey
            ax.scatter([max(a, CLIP)], [y], s=26 if top else 11, color=(S.SRC_OWN if same else S.SRC_OTHER) if top else FURTHER,
                       edgecolor='white', linewidth=0.3, zorder=3 if top else 2, clip_on=False)
        if p['lam'] > 0:
            ax.scatter([p['lam']], [y], s=20, marker='D', color=REM, edgecolor=REM_EDGE, linewidth=0.4, zorder=2)
        ax.scatter([p['r']], [y], s=30, facecolor='none', edgecolor=S.INK, linewidth=0.8, zorder=4)
        # side 3.5 pt: inside the largest dot (5.1 pt) where the two coincide (GRID-1, ROB-2), which stays visible as a ring
        ax.scatter([p['after']], [y], s=12, marker='s', color=AFTER, edgecolor='white', linewidth=0.3, zorder=5)
    ax.axvline(1.0, color=S.OK, linewidth=1.0, linestyle=(0, (3, 2)), zorder=0)
    ax.text(1.06, -0.75, 'bound', ha='left', va='bottom', fontsize=6.5, color=S.OK)
    ax.set_xscale('log')
    ax.set_xlim(CLIP, 70)
    ax.set_xticks([0.01, 0.1, 1, 10])
    ax.set_xticklabels(['0.01', '0.1', '1', '10'])
    ax.minorticks_off()
    ax.set_yticks(range(len(rows)))
    ax.set_yticklabels([p['pair'] for p in rows])
    ax.set_ylim(len(rows) - 0.5, -0.9)
    ax.tick_params(axis='y', length=0)
    for sp in ('top', 'right'):
        ax.spines[sp].set_visible(False)
    ax.set_xlabel('contribution relative to the bound (log)')
    ms = dict(marker='o', linestyle='none', markeredgecolor='white')
    h = [Line2D([], [], markersize=5, color=S.SRC_OTHER, label='largest, another model', **ms),
         Line2D([], [], markersize=5, color=S.SRC_OWN, label='largest, same model', **ms),
         Line2D([], [], markersize=3.4, color=FURTHER, label='further sources', **ms),
         Line2D([], [], marker='o', linestyle='none', markersize=5.5, markerfacecolor='none', markeredgecolor=S.INK, label='propagated radius $r_e$'),
         Line2D([], [], marker='s', markersize=3.5, color=AFTER, markeredgecolor='none', linestyle='-', linewidth=0.9,
                label='after removing the largest')]
    h[-1].set_color(SEGMENT); h[-1].set_markerfacecolor(AFTER)
    fig.legend(handles=h, loc='lower center', ncol=3, bbox_to_anchor=(0.5, -0.01), handlelength=1.0, columnspacing=0.8,
               handletextpad=0.4)
    fig.subplots_adjust(bottom=0.30, left=0.20, right=0.97, top=0.97)     # plot area as in the 3-row layout (1.89 in)
    return S.save(fig, S.out_name(os.path.join(S.ROOT, 'results', 'rq3_score', 'figures', 'attribution')))


def main():
    n = S.palette_arg(sys.argv)
    if n is not None:
        S.set_palette(n)
    S.apply()
    rows = data()
    paths = draw(rows)
    print('pairs %d; dots %d; clipped at the left edge (< %g of the bound): %d (%s)' % (
        len(rows), sum(len(p['dots']) for p in rows), CLIP, sum(1 for p in rows for d in p['dots'] if d[0] < CLIP),
        ', '.join('%s %.2g' % (p['pair'], d[0]) for p in rows for d in p['dots'] if d[0] < CLIP)))
    ok = [p['pair'] for p in rows if p['after'] <= 1]
    print('after removing the largest at or below the bound: %d of %d (%s)' % (len(ok), len(rows), ', '.join(ok)))
    print('wrote', *paths)


if __name__ == '__main__':
    main()
