"""Phase 2, V2: mmscore.state against oracle v3 (tools/oracle_cz3.py) on the 27
subjects (11 v2, CoCoME, 15 UncertainTree), all affine elements, under the
PREREG §3 rule. Oracle v3 is used as it is; the decided differences between it
and the module are classified, not hidden:

  root          oracle: own set, D undefined.   module: D = own set (OQ-3)
                -> module D compared with the oracle's own set
  B / rho       SEMANTICS 12.1 third amendment (approved 2026-10-01): B = D n L_e,
                L_e the value limits; the oracle is extended additively with
                oracle_cz3.retained_from_limits, applied to the oracle's own D
  spec_bound    oracle: a fixed root.  module: pass-through of the bounded
                quantity (OQ-3/4) -> compared with the oracle's bounded element
  OQ-5          module undefined because of an unknown-gain relation; oracle
                reads the literal constant -> counted, not compared
  nonlinear     oracle UNMODELLED -> skipped here (V3, enclosure)
Status agreement is compared exactly (ok / empty / undefined).
Writes out/oracle_compare.csv and prints the counts and max relative differences.
"""
import csv
import glob
import json
import os
import sys
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
sys.path.insert(0, HERE)
import oracle_cz3 as v3  # noqa: E402

OUT = os.environ.get('CAUSA_OUT') or os.path.join(ROOT, 'results', 'rq2_unfold', 'rerun', 'oracle')
V2 = [('automotive', 'ev_powertrain_mms.json'), ('railway', 'railway_etcs_braking_mms.json'),
      ('medical', 'icu_hemodynamics_mms.json'), ('satellite', 'cubesat_power_budget_mms.json'),
      ('building_hvac', 'office_thermal_balance_mms.json'), ('robot_welding', 'robot_welding_cell_mms.json'),
      ('wind_turbine', 'wind_turbine_fatigue_mms.json'), ('smart_grid', 'grid_frequency_response_mms.json'),
      ('water_process', 'water_dosing_thermal_mms.json'), ('deltaiot', '../DeltaIOT-data/deltaiot_mms.json'),
      ('brake_caliper', 'brake_caliper_clearance_mms.json')]   # src/+mmscore/+io/corpus.m


def eq(x, y):
    return abs(x - y) <= 1e-9 * max(1.0, abs(y)) and abs(x - y) <= 1e-6 * max(abs(x), abs(y)) + 1e-15


def rel(x, y):
    return abs(x - y) / max(abs(x), abs(y), 1e-300)


def subjects():
    out = [('v2/' + n, os.path.join(ROOT, 'subjects', 'corpus', 'data', 'CPS-MMS-dataset', f), None) for n, f in V2]
    out.append(('cocome', os.path.join(ROOT, 'subjects', 'cocome', 'cocome_mms.json'),
                'cocome_qos_01_trading_system_sale'))
    for f in sorted(glob.glob(os.path.join(ROOT, 'subjects', 'uncertaintree', 'utree_*_mms.json'))):
        out.append(('utree/' + os.path.basename(f), f, None))
    return out


def main():
    mod = {}
    for r in csv.DictReader(open(os.path.join(OUT, 'subjects_state.csv'), encoding='utf-8')):
        mod[(r['label'], r['element'])] = r
    rows = []
    cls = Counter()
    maxrel = Counter()
    for label, fp, sid in subjects():
        scs = v3.load(fp)
        sc = scs[0] if sid is None else [s for s in scs if s['sid'] == sid][0]
        res, _ = v3.run(sc)
        eqs = v3.equations(sc, {})
        orc = {e: (blo, bhi, st, dlo, dhi) for (e, blo, bhi, st, dlo, dhi) in res}
        bounded = {r['tgt']: r['src'] for r in sc['rels'] if r['rule']}

        def oracle_D(x):
            """oracle v3's D (a root: its own set, OQ-3); None if not modelled."""
            blo, bhi, st, dlo, dhi = orc[x]
            if st == 'root':
                return blo, bhi, 'ok'
            if st == 'UNMODELLED':
                return None, None, 'UNMODELLED'
            if dlo is None:
                return None, None, st
            return dlo, dhi, 'ok'                     # D is defined even where v3's band-B was empty
        for e in orc:
            m = mod.get((label, e))
            if m is None:
                rows.append((label, e, 'missing_in_module', '', '', '', '')); cls['missing_in_module'] += 1
                continue
            kind = m['kind']
            q = bounded.get(e) if kind == 'spec_bound' else e        # pass-through (unchanged)
            dlo, dhi, ost = oracle_D(q)
            klass = 'spec_bound' if kind == 'spec_bound' else ('root' if orc[q][2] == 'root' else 'target')
            if ost == 'UNMODELLED':
                rows.append((label, e, 'nonlinear_skipped', m['D_status'], '', '', m['reasons'])); cls['nonlinear_skipped'] += 1
                continue
            if m['D_status'] == 'undefined' and ('unknown_gain' in m['reasons'] or 'upstream_undefined' in m['reasons']):
                rows.append((label, e, 'OQ-5_undefined', m['D_status'], '', '', m['reasons'])); cls['OQ-5_undefined'] += 1
                continue
            if m['D_status'] != ost:
                rows.append((label, e, klass + ':D_STATUS_MISMATCH', m['D_status'], ost, '', m['reasons']))
                cls[klass + ':D_STATUS_MISMATCH'] += 1
                continue
            # B / rho: the oracle extended with the value limits (retained_from_limits)
            blo, bhi, bst = v3.retained_from_limits(sc, eqs, q, dlo, dhi)
            mst = {'ok': 'ok', 'empty': 'empty_retained'}.get(m['B_status'], None)
            if mst is None:
                mst = 'no_specification' if 'no_specification' in m['reasons'] else (
                    'limit_not_fixed' if 'limit_not_fixed' in m['reasons'] else m['B_status'])
            vals = [('D_lo', float(m['D_lo']), dlo), ('D_hi', float(m['D_hi']), dhi)]
            ok, det = True, []
            if mst != bst:
                ok = False; det.append('B status module %s oracle %s' % (mst, bst))
            elif bst == 'ok':
                vals += [('B_lo', float(m['B_lo']), blo), ('B_hi', float(m['B_hi']), bhi)]
            for name, x, y in vals:
                maxrel[klass] = max(maxrel[klass], rel(x, y))
                if not eq(x, y):
                    ok = False
                    det.append('%s module %.17g oracle %.17g' % (name, x, y))
            cls['B ' + bst] += 1
            k2 = klass + (':equal' if ok else ':DIFFER')
            cls[k2] += 1
            rows.append((label, e, k2, m['D_status'] + '/' + mst, ost + '/' + bst,
                         '%.3g' % max(rel(x, y) for _, x, y in vals), '; '.join(det)))
    with open(os.path.join(OUT, 'oracle_compare.csv'), 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f)
        w.writerow(['label', 'element', 'class', 'module_status', 'oracle_status', 'max_rel', 'detail'])
        w.writerows(rows)
    for k, v in sorted(cls.items()):
        print('%-32s %d' % (k, v))
    for k, v in maxrel.items():
        print('max relative difference, %-12s %.3g' % (k, v))
    for r in rows:
        if 'DIFFER' in r[2] or 'MISMATCH' in r[2] or 'missing' in r[2]:
            print('  ', r)


if __name__ == '__main__':
    main()
