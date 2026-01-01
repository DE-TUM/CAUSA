"""Data for Fig. 5 (rq1_dots) and Fig. 6 (rq2_rel), read from the stamped A5 records at a git ref
(default: tag icsa2027-eval). No value is typed in: every number comes from the record files below.

Records, per corpus pair (the 16 multi-source corpus pairs; CoCoME and UncertainTree are not plotted):
- results_v21/a5/{subjects,v21}/rq3_arm1.csv  single-source arm: expected_share per strategy
- results_v21/a5/{subjects,v21}/rq3_arm2.csv  joint arm: status and cut (total tightening) per strategy,
                                               exhaustive size (each removed source counts 1)
- results_v21/a5/{subjects,v21}/*_plan.json    CAUSA-joint candidate and certified gap gamma (A5-1)
- results_v21/a5/greedy_contrib.csv           greedy by contribution vs CAUSA-joint (tie flag)

Pair order: ascending by CAUSA's single-source share (the order of Fig. 5); Fig. 6 uses the same order.
Each output starts with '#' lines naming the ref, the record paths and their provenance stamps.

usage: python make_fig_data.py [ref]   (run from figsrc/; writes data/rq1_pairs.csv, data/rq2_rel.csv,
       data/fig5_shares.csv)
"""
import csv
import io
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..'))
sys.path.insert(0, os.path.join(ROOT, 'eval', 'common'))
import causa_root  # noqa: E402
REF = sys.argv[1] if len(sys.argv) > 1 else 'icsa2027-eval'
OUTD = os.path.join(ROOT, 'results', 'rq3_score', 'figures', 'data')   # CAUSA: generated figure data
SETS = ('subjects', 'v21')


def show(path):
    return causa_root.record(REF, path)   # CAUSA: the copied record


def stamped_csv(path):
    text = show(path)
    stamp = next((l for l in text.splitlines() if l.startswith('#')), '(no stamp)')
    rows = list(csv.DictReader(io.StringIO('\n'.join(l for l in text.splitlines() if not l.startswith('#')))))
    return rows, stamp


def label(task):
    r = task.split('/')[-1]
    return r[2:] if r.startswith('R-') else r


def main():
    os.makedirs(OUTD, exist_ok=True)
    commit = causa_root.ref_commit(REF)[:7]
    head = ['# ref %s (commit %s); records:' % (REF, commit)]
    a1, a2, plan = [], [], {}
    for s in SETS:
        for name, acc in (('rq3_arm1.csv', a1), ('rq3_arm2.csv', a2)):
            p = 'results_v21/a5/%s/%s' % (s, name)
            rows, st = stamped_csv(p)
            acc += rows
            head.append('#   %s  %s' % (p, st.lstrip('# ')))
        for p in causa_root.record_list(REF, 'results_v21/a5/%s' % s):
            if p.endswith('_plan.json'):
                d = json.loads(show(p))
                for t in (d['tasks'] if isinstance(d, dict) else d):
                    plan[t['id']] = t
                head.append('#   %s  %s' % (p, d.get('provenance', '(no stamp)') if isinstance(d, dict) else '(no stamp)'))
    gc, gst = stamped_csv('results_v21/a5/greedy_contrib.csv')
    head.append('#   results_v21/a5/greedy_contrib.csv  %s' % gst.lstrip('# '))
    gcd = {r['task']: r for r in gc if r.get('task')}
    # ---------------- the 16 multi-source corpus pairs
    tasks = sorted({r['task'] for r in a1 if r['task'].startswith(('v2/', 'v21/')) and r['n_R_e'] != '1'})
    A1 = {(r['task'], r['strategy']): r for r in a1}
    A2 = {(r['task'], r['strategy']): r for r in a2}

    def share(t, s):
        r = A1.get((t, s))
        return float(r['expected_share']) if r and r.get('status') == 'ok' and r.get('expected_share') not in ('', None) else float('nan')
    order = sorted(tasks, key=lambda t: share(t, 'causa'))
    # ---------------- Fig. 5
    with open(os.path.join(OUTD, 'rq1_pairs.csv'), 'w', newline='', encoding='utf-8') as f:
        f.write('\n'.join(head) + '\n')
        f.write('y pair impact causa affine band\n')
        for y, t in enumerate(order, 1):
            f.write('%d %s %r %r %r %r\n' % (y, label(t), share(t, 'impact_analysis_uniform'), share(t, 'causa'),
                                              share(t, 'affine'), share(t, 'largest_band')))
    with open(os.path.join(OUTD, 'fig5_shares.csv'), 'w', newline='', encoding='utf-8') as f:
        f.write('\n'.join(head) + '\n')
        w = csv.writer(f, lineterminator='\n')   # CAUSA: LF, as the committed record
        w.writerow(['pair', 'causa_share', 'causa_share_3dp', 'resolved', 'r_after', 'bound'])
        for t in order:
            r = A1[(t, 'causa')]
            w.writerow([label(t), repr(share(t, 'causa')), '%.3f' % share(t, 'causa'), r['resolved'], r['r_after'], r['bound']])
    # ---------------- Fig. 6
    DEC = ('ok', 'non_monotone')

    def cut(t, s):
        r = A2.get((t, s))
        return float(r['cut']) if r and r.get('status') in DEC and r.get('cut') not in ('', None) else None
    with open(os.path.join(OUTD, 'rq2_rel.csv'), 'w', newline='', encoding='utf-8') as f:
        f.write('\n'.join(head) + '\n')
        f.write('# ablation_differs: |coefficient-joint - CAUSA-joint| above the A5-1 tie tolerance '
                '(gamma + 1e-6 on A3-retry pairs, 1e-6 otherwise); greedy_contrib_tie from greedy_contrib.csv\n')
        f.write('y pair causa coefficient greedy tightenall exhaustive ablation_differs greedy_contrib_tie\n')
        for y, t in enumerate(order, 1):
            c = cut(t, 'causa_joint')
            pj = (plan.get(t) or {}).get('causa_joint') or {}
            tol = (float(pj['gap']) + 1e-6) if pj.get('candidate') == 'C3_retry_1e-6' else 1e-6
            co = cut(t, 'coef_joint')
            ex = A2.get((t, 'exhaustive'))
            exs = float(ex['size']) if ex and ex.get('status') == 'ok' else None

            def rel(v):
                return repr(v / c) if (v is not None and c) else 'nan'
            diff = int(c is not None and co is not None and abs(co - c) > tol)
            f.write('%d %s %s %s %s %s %s %d %s\n' % (y, label(t), repr(c) if c is not None else 'nan', rel(co),
                                                     rel(cut(t, 'greedy_largest_band')), rel(cut(t, 'tighten_all')),
                                                     rel(exs), diff, gcd.get(t, {}).get('tie', '') or 'nan'))
    print('pairs: %d; order: %s; plans read: %d' % (len(order), ' '.join(label(t) for t in order), len(plan)))


if __name__ == '__main__':
    main()
