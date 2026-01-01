"""Phase 2, V1: compare mmscore.state on the fixtures with the hand expectations.

Inputs: out/fixtures_state.csv, out/fixtures_nl.jsonl, out/fixtures_attr.jsonl
(written by run_fixtures.m) and fixtures/EXPECTED.json (hand-derived, written
before any code). A mismatch is a finding; an expectation is never edited here.

Comparison rule (eval_fix/lp_scaling/PREREG.md §3), both must hold:
    |x-y| <= 1e-9*max(1,|y|)   and   |x-y| <= 1e-6*max(|x|,|y|) + 1e-15
"""
import csv
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', 'common'))
from prov import nocomment, stamp_line  # noqa: E402
OUT = os.environ.get('P2_OUT') or os.path.join(HERE, '..', '..', '..', 'results', 'rq2_unfold', 'rerun', 'fixtures')   # inputs and output (default as before)


def eq(x, y):
    return abs(x - y) <= 1e-9 * max(1.0, abs(y)) and abs(x - y) <= 1e-6 * max(abs(x), abs(y)) + 1e-15


def jl(name):
    p = os.path.join(OUT, name)
    return [json.loads(l) for l in nocomment(open(p, encoding='utf-8')) if l.strip()] if os.path.exists(p) else []


def fl(v):
    if isinstance(v, str):
        return float({'Inf': 'inf', '-Inf': '-inf'}.get(v, v))
    return float(v)


rows = {}
refused = {}
for r in csv.DictReader(nocomment(open(os.path.join(OUT, 'fixtures_state.csv'), encoding='utf-8'))):
    if r['kind'] == 'load_refused':
        refused[r['label']] = r['reasons']
        continue
    rows[(r['label'], r['element'])] = r
NL = {(d['label'], d['element']): d for d in jl('fixtures_nl.jsonl')}
AT = {(d['label'], d['element']): d for d in jl('fixtures_attr.jsonl')}
EXP = json.load(open(os.path.join(HERE, '..', '..', '..', 'subjects', 'fixtures', 'rq2', 'EXPECTED.json'), encoding='utf-8'))

results = []   # (fixture, element, check, ok, detail)


def rec(fx, el, chk, ok, detail=''):
    results.append((fx, el, chk, bool(ok), detail))


def interval(row, which):
    st = row[which + '_status']
    if st != 'ok':
        return st, None
    return 'ok', (float(row[which + '_lo']), float(row[which + '_hi']))


def check_set(fx, el, row, which, want):
    st, iv = interval(row, which)
    if isinstance(want, str):
        wst = want.split(':')[0]
        ok = st == wst
        detail = 'got %s %s (%s)' % (st, iv, row['reasons'])
        if ok and ':' in want:
            alts = want.split(':', 1)[1].split(' ')[0].split('|')
            ok = any(a in row['reasons'] for a in alts)
            if row.get('detail'):
                detail += ' detail: ' + row['detail']
        rec(fx, el, which, ok, 'want %s; %s' % (want, detail))
        return
    ok = st == 'ok' and eq(iv[0], float(want[0])) and eq(iv[1], float(want[1]))
    rec(fx, el, which, ok, 'want %s got %s %s' % (want, st, iv))


def iv_from_formula(formula_kind, lo, hi):
    return formula_kind(lo, hi)


FORMULA = {  # D as a function of the implemented (inflated) remainder [lo, hi], DESIGN §5
    ('P08_asymmetric_remainder', 'v'): lambda lo, hi: (1 + (lo + hi) / 2 - (1 + (hi - lo) / 2), 1 + (lo + hi) / 2 + (1 + (hi - lo) / 2)),
    ('P09_nonlinear_chain', 'v'): lambda lo, hi: (36 + (lo + hi) / 2 - (48 + (hi - lo) / 2), 36 + (lo + hi) / 2 + (48 + (hi - lo) / 2)),  # ERRATUM E1
    ('P10_symbolic_affine_no_zeroing', 'v1'): lambda lo, hi: ((lo + hi) / 2 - (1 + (hi - lo) / 2), (lo + hi) / 2 + (1 + (hi - lo) / 2)),
}


for fx, spec in EXP.items():
    if fx.startswith('_'):
        continue
    if 'expected_load' in spec:
        code = spec['expected_load'].split()[1].split(':')[-1]     # e.g. MissingUncertainty, twoDesignations
        rec(fx, '-', 'load', fx in refused and code in refused[fx],
            'want refused (%s); got %s' % (code, refused.get(fx, 'loaded')))
        continue
    for el, want in spec['elements'].items():
        row = rows.get((fx, el))
        if row is None:
            rec(fx, el, 'present', False, 'no row')
            continue
        for which in ('D', 'B'):
            if which in want:
                check_set(fx, el, row, which, want[which])
        if 'r_e' in want:
            st, iv = interval(row, 'D')
            rec(fx, el, 'r_e', st == 'ok' and eq((iv[1] - iv[0]) / 2, float(want['r_e'])), str(iv))
        if 'rho_e' in want:
            st, iv = interval(row, 'B')
            if want['rho_e'] == 'undefined':
                rec(fx, el, 'rho_e', st != 'ok', 'B status %s' % st)
            else:
                rec(fx, el, 'rho_e', st == 'ok' and eq((iv[1] - iv[0]) / 2, float(want['rho_e'])), str(iv))
        nl = NL.get((fx, el))
        if 'linear_part' in want:
            ok = nl is not None and eq(nl['g_c'], float(want['linear_part']['const']))
            det = ''
            if nl is not None:
                grad = nl['grad'] if isinstance(nl['grad'], list) else [nl['grad']]
                for name, v in want['linear_part'].items():
                    if name == 'const':
                        continue
                    j = nl['inputs'].index(name) if isinstance(nl['inputs'], list) else 0
                    ok = ok and eq(grad[j], float(v))
                det = 'g_c %r grad %r' % (nl['g_c'], grad)
            rec(fx, el, 'linear_part', ok, det)
        if 'remainder_exact' in want:
            if nl is None:
                # affine (symbolically) or a degenerate model: no lambda record; exact 0 required
                ok = want['remainder_exact'] == [0, 0]
                rec(fx, el, 'remainder_exact', ok, 'no lambda factor (affine)')
            else:
                lo, hi = [fl(x) for x in nl['rem_raw']]
                w = [float(x) for x in want['remainder_exact']]
                rec(fx, el, 'remainder_exact', eq(lo, w[0]) and eq(hi, w[1]), 'raw %r' % [lo, hi])
        if 'remainder_true' in want and nl is not None:
            lo, hi = [fl(x) for x in nl['rem_raw']]
            t = [float(x) for x in want['remainder_true']]
            o = [float(x) for x in want['remainder_admissible_outer']]
            # bracket ends compared under the same §3 rule as every other value
            # (procedure fix after run 1: the inflation of an upstream lambda
            # widens a downstream hull by ~1e-11, which an exact bound rejects)
            # AMENDMENT A-R (2026-10-01, user decision): the computed remainder
            # must CONTAIN the expected (true) range, exactly, no tolerance; the
            # PREREG 3 tolerance applies only to its EXCESS over the admissible
            # outer bound (an upstream lambda's inflation widens a downstream
            # hull by ~1e-11, P09 v).
            rec(fx, el, 'remainder contains true range', lo <= t[0] and t[1] <= hi, 'raw %r true %r' % ([lo, hi], t))
            ex_ok = (o[0] <= lo or eq(lo, o[0])) and (hi <= o[1] or eq(hi, o[1]))
            rec(fx, el, 'remainder within admissible outer', ex_ok, 'raw %r outer %r' % ([lo, hi], o))
        if 'remainder_true' in want and nl is None:
            rec(fx, el, 'remainder contains true range', False, 'no lambda factor: remainder taken as 0')
        if (fx, el) in FORMULA and nl is not None:
            lo, hi = [fl(x) for x in nl['rem']]
            f = FORMULA[(fx, el)](lo, hi)
            st, iv = interval(row, 'D')
            rec(fx, el, 'D = formula(implemented remainder)', st == 'ok' and eq(iv[0], f[0]) and eq(iv[1], f[1]),
                'D %s formula %r' % (iv, f))
            # the representation: shift = (lo+hi)/2, factor covers [lo,hi], never max(|lo|,|hi|)
            sh, fa = nl['shift'], nl['factor']
            rec(fx, el, 'asymmetric representation', eq(sh, (lo + hi) / 2) and sh - fa <= lo and sh + fa >= hi
                and (lo >= 0 or hi <= 0 or eq(fa, (hi - lo) / 2)), 'shift %r factor %r rem %r' % (sh, fa, [lo, hi]))
        if 'D_tight' in want:
            st, iv = interval(row, 'D')
            w = [float(x) for x in want['D_tight']]
            rec(fx, el, 'D tight (informative)', st == 'ok' and eq(iv[0], w[0]) and eq(iv[1], w[1]),
                'D %s tight %s' % (iv, w))
        if 'input_hull' in want and nl is not None:
            hull = nl['hull'] if isinstance(nl['hull'][0], list) else [nl['hull']]
            for name, w in want['input_hull'].items():
                j = nl['inputs'].index(name)
                rec(fx, el, 'input hull ' + name, eq(hull[j][0], w[0]) and eq(hull[j][1], w[1]),
                    'hull %r want %r' % (hull[j], w))
        if 'attribution' in want:                       # 12.9: undefined contributions
            at = AT.get((fx, el))
            reason = want['attribution'].split(':', 1)[1]
            rec(fx, el, 'attribution ' + want['attribution'], at is not None and 'error' in at and reason in at['error'],
                'got %r' % (at,))
        for key in ('a', 'a_tight'):
            if key in want:
                at = AT.get((fx, el))
                if at is None or 'error' in at:
                    rec(fx, el, key, False, 'no attribution: %r' % at)
                    continue
                srcs = at['sources'] if isinstance(at['sources'], list) else [at['sources']]
                a = at['a'] if isinstance(at['a'], list) else [at['a']]
                amap = dict(zip(srcs, a))
                ok = True
                det = []
                for s, v in want[key].items():
                    if s.startswith('lambda'):
                        if s == 'lambda':
                            got = at['a_lambda']
                        else:
                            continue   # per-factor lambda: covered by the D formula checks
                    else:
                        got = amap.get(s, 0.0)
                    ok = ok and eq(got, float(v))
                    det.append('%s=%r' % (s, got))
                rec(fx, el, key, ok, ' '.join(det))
    for key, bad in spec.get('must_not', {}).items():
        el = key.split('.')[0]
        row = rows.get((fx, el))
        which = 'B' if '.B' in key else 'D'
        if row is None:
            continue
        st, iv = interval(row, which)
        same = st == 'ok' and eq(iv[0], float(bad[0])) and eq(iv[1], float(bad[1]))
        rec(fx, el, 'must_not ' + key, not same, 'got %s' % (iv,))

# ---- reference fixtures (expectations from their own documents, not from code)
REF = [
    ('lp_joint_tiny', 'e', 'D_hw', 1e-10, 'lp_scaling/PREREG.md H4'),
    ('lp_tiny_contribution', 'e', 'D_hw', 1 + 3e-9, 'PREREG.md H5'),
    ('od1_intermediate_narrow_band', 'e', 'D', (0.0, 8.0), 'fixture description'),
    ('od1_joint_determinations', 'e', 'D', (-1.0, 1.0), 'fixture description'),
    ('od1_source_Ab_through_relation', 'e', 'D', (17.6, 22.4), 'fixture description'),
    ('two_model_shared_factor', 'c', 'D', (0.0, 0.0), 'SEMANTICS.md 12.7'),
    ('cocome_mms', 'D_tot', 'D', (5.5080101912579504, 8.246695245361769), 'NONLINEAR_FIXTURE_RT.md step 1'),
    ('cocome_mms', 'U', 'D', (0.24840987975404027, 0.5515901202459597), 'NONLINEAR_FIXTURE_RT.md step 2 (r_U exact)'),
]
for fx, el, what, want, src in REF:
    row = rows.get((fx, el))
    if row is None:
        rec(fx, el, what + ' [' + src + ']', False, 'no row')
        continue
    st, iv = interval(row, 'D')
    if what == 'D_hw':
        ok = st == 'ok' and eq((iv[1] - iv[0]) / 2, want)
    else:
        ok = st == 'ok' and eq(iv[0], want[0]) and eq(iv[1], want[1])
    rec(fx, el, what + ' [' + src + ']', ok, 'got %s %s' % (st, iv))
# negative fixture (OQ-2 decision, 2026-10-01): the single-factor reading of
# correlation is not supported; the scenario must be refused by the loader
rec('corr_transitive_chain', '-', 'load refused (CorrelationOverSubscribed) [OQ-2]',
    'corr_transitive_chain' in refused and 'CorrelationOverSubscribed' in refused['corr_transitive_chain'],
    'got %s' % refused.get('corr_transitive_chain', 'loaded'))
at = AT.get(('lp_tiny_contribution', 'e'))
if at:
    amap = dict(zip(at['sources'], at['a']))
    rec('lp_tiny_contribution', 'e', 'a_e(y)=3e-9, a_e(x)=1 [H5]',
        eq(amap.get('y', 0), 3e-9) and eq(amap.get('x', 0), 1.0), str(amap))

# CoCoME RT: NONLINEAR_FIXTURE_RT.md UPDATE criteria
nl = NL.get(('cocome_mms', 'RT'))
row = rows.get(('cocome_mms', 'RT'))
if nl and row:
    lo, hi = [fl(x) for x in nl['rem_raw']]
    rec('cocome_mms', 'RT', 'R1 remainder contains [-0.126550916227, 1.75054281638]', lo <= -0.126550916227 and hi >= 1.75054281638, str([lo, hi]))
    rec('cocome_mms', 'RT', 'R1 remainder within [-1.032363515731, 3.1341869126752733]', lo >= -1.032363515731 and hi <= 3.1341869126752733, str([lo, hi]))
    st, iv = interval(row, 'D')
    rec('cocome_mms', 'RT', 'R1 D_RT contains exact image [7.5691, 18.3910]', st == 'ok' and iv[0] <= 7.5690979179892928 and iv[1] >= 18.390975796263028, str(iv))
    lin = 4.9499546948625026 + 0.22822375450865151
    lo2, hi2 = [fl(x) for x in nl['rem']]
    c = 11.462254530516434 + (lo2 + hi2) / 2
    h = lin + (hi2 - lo2) / 2
    rec('cocome_mms', 'RT', 'R1 D_RT = centre+shift +- (first order + lambda_U + (hi-lo)/2)', st == 'ok' and eq(iv[0], c - h) and eq(iv[1], c + h),
        'D %s formula %r' % (iv, (c - h, c + h)))
else:
    rec('cocome_mms', 'RT', 'R1', False, 'no RT row or no lambda record')

# checks marked (informative) record the tight value; they are reported, not pass conditions
graded = [r for r in results if '(informative)' not in r[2]]
npass = sum(r[3] for r in graded)
with open(os.path.join(OUT, 'fixtures_check.csv'), 'w', newline='', encoding='utf-8') as f:
    f.write(stamp_line([os.path.join(OUT, 'fixtures_state.csv')], 'eval_fix/phase2/check_fixtures.py'))
    w = csv.writer(f)
    w.writerow(['fixture', 'element', 'check', 'pass', 'detail'])
    w.writerows(results)
for r in results:
    if not r[3] or '-v' in sys.argv:
        print('%s %-34s %-6s %-48s %s' % ('PASS' if r[3] else 'FAIL', r[0], r[1], r[2], r[4]))
info = [r for r in results if '(informative)' in r[2]]
print('graded checks: %d, pass %d, fail %d; informative: %d (%d at the tight value)'
      % (len(graded), npass, len(graded) - npass, len(info), sum(r[3] for r in info)))
