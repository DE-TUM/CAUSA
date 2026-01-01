"""Amendment A9, Stage 1 gate (docs/amendments/A9.md): the point replay (replay.py) against the module.

usage: python a9_agreement.py <tape dir> <out csv>
Per subject (a9_tape.m output: <n>_tape.json, <n>_draws.json):
  k = 1  the replay's D of every element and the remainder records (g_c, coef, rem_raw, shift,
         factor) of every nonlinear equation against the module's (largest relative difference);
  draws  the rule's quantity, replay against re-propagation: largest absolute and relative
         difference, the smallest (replay - module + c_r(1)) (must be >= 0: never below by more than
         the padding), firings of the priv_inverse global-bounds fallback, replay and module wall time
         per evaluation, operations not covered.
Gate (user, 2026-10-08): every subject agrees to 1e-9 relative and is never below by more than c_r(1).
Rows carry the tape's stamp. Exit 0; the gate verdict is in the table and on stdout.
"""
import csv
import glob
import json
import os
import sys
import time
from fractions import Fraction as Fr

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, '..', 'adjust'))
import replay as RP  # noqa: E402
import p3_plan  # noqa: E402


def L(x):
    return x if isinstance(x, list) else ([] if x is None else [x])


def load_tape(f):
    T = json.load(open(f, encoding='utf-8'))
    els = {}
    for k, e in T['elements'].items():
        e = dict(e); e['Gcols'] = [int(c) for c in L(e['Gcols'])]; e['Gval'] = [float(v) for v in L(e['Gval'])]
        e['eqs'] = [int(q) for q in L(e['eqs'])]; e['passthrough'] = int(e['passthrough'])
        els[int(k[1:])] = e
    eqs = {}
    for k, E in T['eqs'].items():
        E = dict(E); E['inputs'] = [int(u) for u in L(E['inputs'])]; E['coeff'] = [float(v) for v in L(E['coeff'])]
        E['in_safe'] = L(E['in_safe']); E['ws'] = {a: float(b) for a, b in (E['ws'] or {}).items()}
        E['offset'] = float(E['offset'] or 0.0) if not isinstance(E['offset'], list) else 0.0
        E['lamCol'] = int(E['lamCol'])
        eqs[int(k[1:])] = E
    T['elements'], T['eqs'], T['target'] = els, eqs, int(T['target'])
    return T


def c_r1(rec):
    """Padding at e at k = 1: sum_r |g_r| c_r / factor_r (A6/A8 padding_of)."""
    own = L(rec['sys']['owner']); g = L(rec['sys']['g'])
    by = {x['owner']: x for x in L(rec.get('lambda_split'))}
    tot = Fr(0)
    for o, gi in zip(own, g):
        if o in by and by[o]['split_ok']:
            tot += abs(Fr(gi)) * p3_plan.padding_of(by[o]) / Fr(by[o]['factor'])
    return float(tot)


def rel(a, b):
    return abs(a - b) / max(abs(b), 1e-300)


def main(tdir, outf):
    rows = []
    stamp = ''
    for tf in sorted(glob.glob(os.path.join(tdir, '*_tape.json')), key=lambda p: int(os.path.basename(p).split('_')[0])):
        T = load_tape(tf)
        stamp = stamp or T.get('stamp', '')
        Dr = json.load(open(tf.replace('_tape.json', '_draws.json'), encoding='utf-8'))
        row = dict(task=T['task'], kind=T['kind'], notes='; '.join(L(T.get('notes'))))
        try:
            r1 = RP.replay(T, {})
            # k = 1: every element's D and every remainder record
            dmax = 0.0
            for i, e in T['elements'].items():
                if e['D_status'] == 'ok' and i in r1['D_all']:
                    for a, b in zip(r1['D_all'][i], L(e['D_ref'])):
                        dmax = max(dmax, rel(a, b) if b != 0 else abs(a - b))
            row['k1_D_max_rel_diff'] = dmax
            tmax = 0.0
            for q, tmr in r1['tm'].items():
                ref = T['eqs'][q].get('tm_ref') or {}
                for key in ('g_c', 'shift', 'factor'):
                    if key in ref:
                        tmax = max(tmax, rel(tmr[key], ref[key]) if ref[key] != 0 else abs(tmr[key]))
                for key in ('coef', 'rem_raw'):
                    for a, b in zip(L(tmr[key]), L(ref.get(key))):
                        tmax = max(tmax, rel(a, b) if b != 0 else abs(a - b))
            row['k1_tm_max_rel_diff'] = tmax
            row['k1_value_rel_diff'] = rel(r1['value'], (L(T['elements'][T['target']]['D_ref'])[1] - L(T['elements'][T['target']]['D_ref'])[0]) / 2 if T['kind'] == 'mag' else L(T['elements'][T['target']]['D_ref'])[1])
            cr = c_r1(T['rec'])
            row['c_r1'] = cr
            mx_abs = mx_rel = 0.0; mn_margin = float('inf'); fb = 0; tr = []; tm = []
            for d in L(Dr['draws']):
                kv = dict(zip(L(Dr['R_e']), L(d['k'])))
                t0 = time.perf_counter(); r = RP.replay(T, kv); tr.append(time.perf_counter() - t0)
                tm.append(d['wall_s'])
                mx_abs = max(mx_abs, abs(r['value'] - d['value'])); mx_rel = max(mx_rel, rel(r['value'], d['value']))
                mn_margin = min(mn_margin, r['value'] - d['value'] + cr)
                fb += r['fallback_count']
            row.update(draws=len(L(Dr['draws'])), max_abs_diff=mx_abs, max_rel_diff=mx_rel, min_replay_minus_module_plus_c_r1=mn_margin,
                       inverse_fallback_firings=fb, replay_s_median=sorted(tr)[len(tr) // 2], module_s_median=sorted(tm)[len(tm) // 2],
                       not_covered='', gate='pass' if (mx_rel <= 1e-9 and mn_margin >= 0) else 'fail')
        except RP.NotCovered as ex:
            row.update(not_covered=str(ex), gate='fail (not covered)')
        rows.append(row)
        print(row)
    keys = []
    for r in rows:
        keys += [k for k in r if k not in keys]
    with open(outf, 'w', newline='', encoding='utf-8') as f:
        if stamp:
            f.write(stamp + '\n')
        w = csv.DictWriter(f, keys, lineterminator='\n'); w.writeheader(); w.writerows(rows)
    print('GATE', 'PASS' if all(r['gate'] == 'pass' for r in rows) else 'FAIL')


if __name__ == '__main__':
    main(*sys.argv[1:3])
