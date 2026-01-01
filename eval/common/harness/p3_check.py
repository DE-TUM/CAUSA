"""Grade the RQ3 fixture run (out/fixtures_{plan.json,runs.jsonl}) against
fixtures/EXPECTED.json (hand-derived, committed 8c621a8 before the code).
Numbers: |x - y| <= 1e-9 (absolute) or the PREREG 3 rule; bisection factors also
within their 2^-40 resolution. Sets compare as sets."""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.environ.get('P3_OUT') or os.path.join(HERE, 'out')
E = json.load(open(os.path.join(HERE, '..', '..', '..', 'subjects', 'fixtures', 'rq34', 'EXPECTED.json')))
_doc = json.load(open(os.path.join(OUT, 'fixtures_plan.json')))
P = {p['id']: p for p in (_doc['tasks'] if isinstance(_doc, dict) else _doc)}
RUN = {r['task']: r for r in (json.loads(l) for l in open(os.path.join(OUT, 'fixtures_runs.jsonl')) if not l.startswith('#'))}
checks = []


def near(x, y, tol=1e-9):
    if x is None or y is None:
        return x is y
    return abs(x - y) <= tol or (abs(x - y) <= 1e-9 * max(1.0, abs(y)) and abs(x - y) <= 1e-6 * max(abs(x), abs(y)) + 1e-15)


def chk(fid, what, got, want, ok=None):
    if ok is None:
        ok = near(got, want) if isinstance(want, (int, float)) and not isinstance(want, bool) and isinstance(got, (int, float)) else got == want
    checks.append((fid, what, got, want, bool(ok)))


def L(x):
    return x if isinstance(x, list) else ([] if x is None else [x])


def removal(run, s):
    return next(r for r in L(run['removal']) if r['source'] == s)


for fid, ex in E.items():
    p, run = P.get(fid), RUN.get(fid)
    if p is None or run is None:
        chk(fid, 'present', False, True); continue
    if 'R_e' in ex:
        chk(fid, 'R_e', sorted(L(p['R_e'])), sorted(ex['R_e']))
    if 'path' in ex:
        chk(fid, 'path set', sorted(L(p['path'])), sorted(ex['path']))
    if 'coupling_only' in ex:
        chk(fid, 'coupling-only', sorted(L(p['coupling_only'])), sorted(ex['coupling_only']))
    if 'r_e' in ex:
        chk(fid, 'baseline r_e', run['baseline'], ex['r_e'])
    for s, v in ex.get('rel_band', {}).items():
        chk(fid, 'rel band %s' % s, p['rel_band'].get(s), v)
    a1 = ex.get('arm1', {})
    for strat in ('causa', 'affine'):
        if strat in a1 and 'choice' in a1[strat]:
            chk(fid, '%s choice' % strat, sorted(L(p[strat])), sorted(a1[strat]['choice']))
        if strat in a1 and 'r' in a1[strat]:
            vals = [removal(run, s)['value'] for s in L(p[strat])]
            chk(fid, '%s r_e\' (mean over ties)' % strat, sum(vals) / len(vals), a1[strat]['r'], ok=near(sum(vals) / len(vals), a1[strat]['r'], 1e-8))
            res = sum(removal(run, s)['resolved'] for s in L(p[strat])) / len(vals)
            chk(fid, '%s resolved fraction' % strat, res, float(a1[strat]['resolved']))
    if 'largest_band' in a1:
        lb = a1['largest_band']
        if 'status' in lb:
            chk(fid, 'largest band status', p['largest_band']['status'], lb['status'])
            chk(fid, 'zero centre', sorted(L(p['zero_centre'])), sorted(lb['zero_centre']))
        else:
            chk(fid, 'largest band choice', p['largest_band']['choice'], lb['choice'][0])
            v = removal(run, p['largest_band']['choice'])
            chk(fid, 'largest band r_e\'', v['value'], lb['r'], ok=near(v['value'], lb['r'], 1e-8))
            chk(fid, 'largest band resolved', int(v['resolved']), lb['resolved'])
    if 'largest_band_evaldefs' in a1:
        lb = a1['largest_band_evaldefs']
        chk(fid, 'largest band (EVAL_DEFINITIONS 1) choice', p['largest_band_evaldefs']['choice'], lb['choice'][0])
        chk(fid, 'largest band (EVAL_DEFINITIONS 1) flagged', bool(L(p['largest_band_evaldefs']['flagged'])), True)
        v = removal(run, lb['choice'][0])
        chk(fid, 'largest band (EVAL_DEFINITIONS 1) r_e\'', v['value'], lb['r'])
    if 'causa_secondary' in a1:
        cs = a1['causa_secondary']; sec = L(run['causa_secondary'])
        if 'status' in cs:                                # A4d: an expected status (e.g. undecided_architecture)
            chk(fid, 'secondary status', sec[0]['status'] if sec else None, cs['status'])
        elif cs.get('k') is None:
            chk(fid, 'secondary: none', all(s['status'] in ('none',) for s in sec), True)
        else:
            s0 = sec[0]
            chk(fid, 'secondary k', s0.get('k'), cs['k'], ok=near(s0.get('k'), cs['k'], 1e-9))
            chk(fid, 'secondary r_e\'', s0.get('value'), cs['r'], ok=near(s0.get('value'), cs['r'], 1e-8))
            chk(fid, 'secondary resolved', int(s0.get('resolved', 0)), cs['resolved'])
    a2 = ex.get('arm2', {})
    for strat, key in (('causa_joint', 'causa_joint'), ('coef_joint', 'coef_joint')):
        if strat not in a2:
            continue
        w, g, pl = a2[strat], run[key], p[key]
        if 'status' in w:
            chk(fid, '%s status' % strat, g['status'], w['status']); continue
        if 'verified_rhat' in w:
            chk(fid, '%s exact r_hat re-verification after rounding' % strat, pl.get('verified_rhat'), True)
        if 'k_a_exact' in w:
            chk(fid, '%s k_a <= exact and within 1 ulp' % strat, g['k']['a'] <= w['k_a_exact'] and w['k_a_exact'] - g['k']['a'] < 2e-16, True)
        chk(fid, '%s status' % strat, g['status'], 'ok')
        if g['status'] != 'ok':
            continue
        if 'k' in w:
            for s, v in w['k'].items():
                chk(fid, '%s k_%s' % (strat, s), g['k'].get(s), v, ok=near(g['k'].get(s), v, 1e-9))
        if 'sum_k' in w:
            chk(fid, '%s sum k' % strat, sum(g['k'].values()), w['sum_k'])
        if 'k_s3' in w:
            chk(fid, '%s k_s3' % strat, g['k'].get('s3'), w['k_s3'])
        if 'rhat' in w:
            chk(fid, '%s r_hat(k*) certified' % strat, pl['rhat_cert'], w['rhat'], ok=near(pl['rhat_cert'], w['rhat'], 1e-9))
        if 'r' in w:
            chk(fid, '%s r_e\' (re-propagated)' % strat, g['value'], w['r'], ok=near(g['value'], w['r'], 1e-8))
        if 'resolved' in w:
            chk(fid, '%s resolved' % strat, int(g['resolved']), w['resolved'])
        for col in ('cut', 'revised', 'models'):
            if col in w:
                chk(fid, '%s %s' % (strat, col), g[col], w[col], ok=near(g[col], w[col], 1e-9))
        if strat == 'causa_joint':
            chk(fid, 'read-back: reported == independent re-propagation', g.get('readback_equal'), True)
            # A1 addition 1: exact upper bound >= verified sum k*, gap reported
            chk(fid, 'dual upper bound >= sum k* (exact)', pl.get('gap_nonneg'), True)
            chk(fid, 'gap <= 1e-9 (includes the 1e-12 interior margin)', pl.get('gap') is not None and pl['gap'] <= 1e-9, True)
            if fid == 'Q05_nonlinear_readback':
                chk(fid, 'read-back: r_e\' differs from r_hat(k*)', abs(g['value_minus_rhat']) > 0.1, True)
    if 'tighten_all' in a2:
        w, g = a2['tighten_all'], run['tighten_all']
        chk(fid, 'tighten-all monotone grid', g.get('monotone'), True)
        chk(fid, 'tighten-all f', g.get('f_lo'), w['f'], ok=g.get('f_lo') is not None and abs(g['f_lo'] - w['f']) <= 1e-9)
        if 'cut' in w:
            chk(fid, 'tighten-all cut', len(L(p['R_e'])) * (1 - g['f_lo']), w['cut'], ok=near(len(L(p['R_e'])) * (1 - g['f_lo']), w['cut'], 1e-8))
    if 'exhaustive' in a2:
        w, g = a2['exhaustive'], run['exhaustive']
        if w.get('status') == 'skipped_cap':
            chk(fid, 'exhaustive status', g['status'], 'skipped_cap')
            chk(fid, 'exhaustive sizes completed', g['sizes_completed'], max(w['sizes_completed']))
            chk(fid, 'exhaustive propagations', g['props'], w['props'])
        else:
            chk(fid, 'exhaustive smallest size', g.get('size'), w['size'])
            got = sorted(sorted(L(s)) for s in L(g.get('subsets')))
            if 'n_subsets' in w:
                chk(fid, 'exhaustive number of meeting subsets', len(got), w['n_subsets'])
            else:
                chk(fid, 'exhaustive subsets', got, sorted(sorted(s) for s in w['subsets']))
            chk(fid, 'exhaustive propagations', g['props'], w['props'])
    if 'greedy_lb' in a2:
        w, g = a2['greedy_lb'], run['greedy']
        if w.get('status') == 'inapplicable_zero_centre':
            chk(fid, 'greedy status', g['status'], w['status'])
        else:
            if 'order' in w:
                chk(fid, 'greedy order', L(p['greedy_order']), w['order'])
            chk(fid, 'greedy removed', L(g.get('removed')), w['removed'])
            chk(fid, 'greedy last', g.get('last'), w['last'])
            kl = g.get('bisect', {}).get('f_lo')
            chk(fid, 'greedy k_last', kl, w['k_last'], ok=kl is not None and abs(kl - w['k_last']) <= 1e-9)
            for col in ('cut', 'revised', 'models'):
                if col in w:
                    chk(fid, 'greedy %s' % col, g.get(col), w[col], ok=near(g.get(col), w[col], 1e-8))
            if 'resolved' in w:
                chk(fid, 'greedy resolved', int(g.get('resolved', 0)), w['resolved'])
    if 'greedy_contrib' in a2:                            # A5 (pre-registered cde7c70)
        w, g = a2['greedy_contrib'], run['greedy_contrib']
        chk(fid, 'greedy_contrib status', g['status'], w.get('status', 'ok'))
        if 'order' in w:
            chk(fid, 'greedy_contrib order', L(p['contrib_order']), w['order'])
        chk(fid, 'greedy_contrib removed', L(g.get('removed')), w['removed'])
        chk(fid, 'greedy_contrib last', g.get('last'), w['last'])
        kl = g.get('bisect', {}).get('f_lo')
        chk(fid, 'greedy_contrib k_last', kl, w['k_last'], ok=kl is not None and abs(kl - w['k_last']) <= 1e-9)
        for col in ('cut', 'revised'):
            if col in w:
                chk(fid, 'greedy_contrib %s' % col, g.get(col), w[col], ok=near(g.get(col), w[col], 1e-8))
        if 'resolved' in w:
            chk(fid, 'greedy_contrib resolved', int(g.get('resolved', 0)), w['resolved'])
    for s_, v_ in ex.get('removal', {}).items():          # A5: single-removal r' (Q11)
        got = removal(run, s_)['value']
        chk(fid, "removal r' of %s" % s_, got, v_, ok=near(got, v_, 1e-8))

bad = [c for c in checks if not c[4]]
for c in checks:
    print('%s %-28s %-48s got %r want %r' % ('PASS' if c[4] else 'FAIL', c[0], c[1], c[2], c[3]))
print('\n%d of %d checks pass' % (len(checks) - len(bad), len(checks)))
sys.exit(1 if bad else 0)
