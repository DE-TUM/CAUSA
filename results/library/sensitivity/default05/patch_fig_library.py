"""Patch figsrc/make_rq4_adjust.py: optional library aggregate row in adjust_corpus (--library)."""
import sys

p = sys.argv[1]
t = open(p, encoding='utf-8', newline='').read()
reps = [
    ("def corpus_figure(order, R):\n    \"\"\"adjust_corpus: heatmap of the total tightening relative to CAUSA, pairs x strategies, log scale 1-6.\"\"\"",
     "def corpus_figure(order, R, lib=None):\n    \"\"\"adjust_corpus: heatmap of the total tightening relative to CAUSA, pairs x strategies, log scale 1-6.\n"
     "    lib: optional {strategy: ratio or None}, the LibraryCorpus library aggregate drawn as one more row below a thin rule.\"\"\""),
    ("    n, m = len(order), len(CORPUS_COLS)\n    W, H = 3.5, 2.9\n    x0, cw, top, rh = 0.50, 0.518, 0.36, 0.20         # row labels, cell width, column labels, row height (inches)\n",
     "    n, m = len(order), len(CORPUS_COLS)\n    W, H = 3.5, 2.9\n    x0, cw, top, rh = 0.50, 0.518, 0.36, 0.20         # row labels, cell width, column labels, row height (inches)\n"
     "    rows, labels = [R[t] for t in order], [label(t) for t in order]\n"
     "    if lib is not None:                             # one more row; the corpus rows keep their place\n"
     "        rows.append(lib); labels.append('Library'); n += 1; H += rh\n"),
    ("    for i, t in enumerate(order):\n        for j, (k, _) in enumerate(CORPUS_COLS):\n            v = R[t].get(k)\n            if v is None:\n                na.append((label(t), k))",
     "    for i, (Ri, lab) in enumerate(zip(rows, labels)):\n        for j, (k, _) in enumerate(CORPUS_COLS):\n            v = Ri.get(k)\n            if v is None:\n                na.append((lab, k))"),
    ("    ax.set_xlim(0, m); ax.set_ylim(n, 0)\n",
     "    ax.set_xlim(0, m); ax.set_ylim(n, 0)\n"
     "    if lib is not None:                             # thin rule between the corpus pairs and the library row\n"
     "        ax.plot([0, m], [n - 1, n - 1], color=S.INK, linewidth=0.5, clip_on=False, zorder=5)\n"),
    ("    ax.set_yticks([i + 0.5 for i in range(n)]); ax.set_yticklabels([label(t) for t in order])",
     "    ax.set_yticks([i + 0.5 for i in range(n)]); ax.set_yticklabels(labels)"),
    ("    p2, na, vmax = corpus_figure(order, R)",
     "    lib = None\n"
     "    if '--library' in sys.argv:                     # LibraryCorpus library aggregate (figsrc/data/library_adjust.csv)\n"
     "        lib = {r['strategy']: (float(r['ratio_to_eq8']) if r['ratio_to_eq8'] else None)\n"
     "               for r in csv.DictReader(l for l in open(os.path.join(HERE, 'data', 'library_adjust.csv'), encoding='utf-8') if not l.startswith('#'))}\n"
     "    p2, na, vmax = corpus_figure(order, R, lib)"),
]
for a, b in reps:
    assert t.count(a) == 1, a[:80]
    t = t.replace(a, b)
open(p, 'w', encoding='utf-8', newline='').write(t)
print('patched')
