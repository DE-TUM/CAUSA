"""Centre-in-own-set check for every declared uncertainty source in CAUSA (read-only).

For a source with zonotope {c + G xi : A xi = b, |xi|_inf <= 1}, c lies in Z iff
there is xi with G xi = 0, A xi = b, |xi|_inf <= 1.  Empty A: trivially true (xi = 0).
Non-empty A: LP (HiGHS) then exact confirmation in Fractions (witness or Farkas certificate).

Usage: python center_check.py   (writes center_check.csv, sources_all.csv, summary.json next to itself)
"""
import csv, glob, json, os, re, sys
from fractions import Fraction as F

import numpy as np
from scipy.optimize import linprog

REPO = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..'))
OUT = os.path.dirname(os.path.abspath(__file__))
TOL_K = 1e-9


def rel(p):
    return os.path.relpath(p, REPO).replace('\\', '/')


def fr(x):
    if isinstance(x, bool):
        raise TypeError('bool in numeric field')
    if isinstance(x, int):
        return F(x)
    if isinstance(x, float):
        return F(x)  # exact binary value
    raise TypeError(f'non-numeric {x!r}')


# ---------------------------------------------------------------- subjects
def subject_files():
    S = []
    for f in sorted(glob.glob(REPO + '/subjects/corpus/data/**/*.json', recursive=True)):
        S.append(('corpus_v2.1/' + rel(f).split('/')[3], f))
    for f in ['subjects/cocome/cocome_mms.json', 'subjects/cocome/cocome_mms_affine.json']:
        S.append(('cocome', REPO + '/' + f))
    for f in sorted(glob.glob(REPO + '/subjects/uncertaintree/*_mms.json')):
        S.append(('uncertaintree', f))
    for f in sorted(glob.glob(REPO + '/subjects/aadl/*/*_mms.json')):
        S.append(('aadl_A', f))
    for f in sorted(glob.glob(REPO + '/subjects/aadl/*/*_mms_B.json')):
        S.append(('aadl_B', f))
    for f in sorted(glob.glob(REPO + '/subjects/fixtures/**/*.json', recursive=True)):
        S.append(('fixtures', f))
    return S


def iter_elements(obj, sid=None):
    """Yield (scenario_id, element) for every dict holding uncertainty.zonotope."""
    if isinstance(obj, dict):
        if 'scenario_id' in obj:
            sid = obj['scenario_id']
        u = obj.get('uncertainty')
        if isinstance(u, dict) and isinstance(u.get('zonotope'), dict):
            yield sid, obj
        for k, v in obj.items():
            if k == 'uncertainty':
                continue
            yield from iter_elements(v, sid)
    elif isinstance(obj, list):
        for v in obj:
            yield from iter_elements(v, sid)


def as_matrix(G):
    """G: scalar centre -> one row. list of numbers = one row with len(G) generators; list of lists = matrix."""
    if G is None or G == []:
        return []
    if isinstance(G, list) and all(not isinstance(x, list) for x in G):
        return [list(G)]
    return [list(r) for r in G]


def as_vec(b):
    if b is None:
        return []
    if isinstance(b, list):
        out = []
        for x in b:
            out.extend(x if isinstance(x, list) else [x])
        return out
    return [b]


# ---------------------------------------------------------------- exact linear algebra
def rref_solve(M, r, fixed):
    """Solve M x = r exactly with variables in `fixed` (dict idx->Fraction) fixed;
    remaining free vars: pivot vars solved, non-pivot vars set to 0. Returns x or None."""
    n = len(M[0]) if M else 0
    free = [j for j in range(n) if j not in fixed]
    rows = []
    for i, row in enumerate(M):
        rhs = r[i] - sum(row[j] * fixed[j] for j in fixed)
        rows.append([row[j] for j in free] + [rhs])
    m = len(free)
    piv = []
    ri = 0
    for c in range(m):
        p = next((i for i in range(ri, len(rows)) if rows[i][c] != 0), None)
        if p is None:
            continue
        rows[ri], rows[p] = rows[p], rows[ri]
        pv = rows[ri][c]
        rows[ri] = [v / pv for v in rows[ri]]
        for i in range(len(rows)):
            if i != ri and rows[i][c] != 0:
                fct = rows[i][c]
                rows[i] = [a - fct * b for a, b in zip(rows[i], rows[ri])]
        piv.append(c)
        ri += 1
    for i in range(ri, len(rows)):
        if rows[i][m] != 0:
            return None
    x = dict(fixed)
    for j in free:
        x[j] = F(0)
    for i, c in enumerate(piv):
        x[free[c]] = rows[i][m]
    return [x[j] for j in range(n)]


def check_point(M, r, x):
    ok_eq = all(sum(a * xi for a, xi in zip(row, x)) == ri for row, ri in zip(M, r))
    ok_box = all(abs(xi) <= 1 for xi in x)
    return ok_eq and ok_box


def decide(Gm, Am, b):
    """Return (verdict, summary, lp_status)."""
    n = len(Gm[0])
    M = [[fr(v) for v in row] for row in Gm] + [[fr(v) for v in row] for row in Am]
    r = [F(0)] * len(Gm) + [fr(v) for v in b]
    Mf = np.array([[float(v) for v in row] for row in M])
    rf = np.array([float(v) for v in r])
    lp = linprog(np.zeros(n), A_eq=Mf, b_eq=rf, bounds=[(-1, 1)] * n, method='highs')
    lp_status = {0: 'feasible', 2: 'infeasible'}.get(lp.status, f'status{lp.status}')
    # --- exact witness attempts
    cands = []
    cands.append(('xi=0', [F(0)] * n))
    if lp.status == 0:
        xl = [F(float(v)).limit_denominator(10 ** 12) for v in lp.x]
        cands.append(('rationalised LP point', xl))
        fixed = {j: F(int(np.sign(v))) for j, v in enumerate(lp.x) if abs(abs(v) - 1) < 1e-9}
        xs = rref_solve(M, r, fixed)
        if xs is not None:
            cands.append(('exact solve on LP support (bounds-active vars fixed)', xs))
        xs = rref_solve(M, r, {})
        if xs is not None:
            cands.append(('exact basic solution', xs))
    for name, x in cands:
        if check_point(M, r, x):
            wit = '[' + ', '.join(str(v) for v in x) + ']'
            return 'pass', f'witness {name}: xi={wit}; G xi = 0, A xi = b, |xi|<=1 checked exactly', lp_status
    # --- exact Farkas: y with y.r > ||M^T y||_1  (=> no xi in box with M xi = r)
    if lp.status == 2 or True:
        k = len(M)
        # maximise y.r - sum t  s.t. -t <= M^T y <= t, y in [-1,1]
        c = np.concatenate([-rf, np.ones(n)])
        Aub = np.block([[Mf.T, -np.eye(n)], [-Mf.T, -np.eye(n)]])
        bub = np.zeros(2 * n)
        d = linprog(c, A_ub=Aub, b_ub=bub, bounds=[(-1, 1)] * k + [(0, None)] * n, method='highs')
        if d.status == 0:
            for den in (10 ** 6, 10 ** 9, 10 ** 12, None):
                y = [F(float(v)) if den is None else F(float(v)).limit_denominator(den) for v in d.x[:k]]
                lhs = sum(yi * ri for yi, ri in zip(y, r))
                l1 = sum(abs(sum(M[i][j] * y[i] for i in range(k))) for j in range(n))
                if lhs - l1 > 0:
                    return 'fail', f'Farkas y={[str(v) for v in y]}: y.(0;b) - ||[G;A]^T y||_1 = {lhs - l1} > 0 (exact)', lp_status
    return 'undecided', 'no exact witness or certificate found', lp_status


# ---------------------------------------------------------------- revisions
def load_task_map():
    """task id -> (file basename, sid) from the harness task definitions."""
    tm = {}
    for f in glob.glob(REPO + '/eval/common/harness/tasks_original/*.json') + [REPO + '/subjects/fixtures/rq34/tasks_fixtures.json']:
        for t in json.load(open(f, encoding='utf-8')):
            tm[t['id']] = (os.path.basename(t['file']), t['sid'], rel(f))
    return tm


def sid_of_task(task, tm):
    if task in tm:
        return tm[task][1], tm[task][0]
    m = re.match(r'^aadl/[^/]+/([^/]+)/', task)
    if m:
        return m.group(1), None
    return task, None  # try the task id itself as a scenario id


REV = []  # (task, source, k, strategy, path)


def add(task, src, k, strat, path):
    if isinstance(k, (int, float)) and not isinstance(k, bool):
        REV.append((task, src, float(k), strat, path))


def harvest_obj(o, task, path, stratpath='', sources_ctx=None):
    if isinstance(o, dict):
        task = o.get('task', o.get('id', task)) if isinstance(o.get('task', o.get('id', task)), str) else task
        sctx = o.get('sources', sources_ctx)
        if isinstance(sctx, list) and not all(isinstance(s, str) for s in sctx):
            sctx = [s.get('name') if isinstance(s, dict) else s for s in sctx]
        for key, v in o.items():
            sp = stratpath + '/' + key
            if key == 'k' or key == 'k_failed_prop1':
                if isinstance(v, dict):
                    for s, kv in v.items():
                        add(task, s, kv, sp, path)
                elif isinstance(v, (int, float)) and 'source' in o:
                    add(task, o['source'], v, sp, path)
                elif isinstance(v, list) and isinstance(sctx, list) and len(sctx) == len(v):
                    for s, kv in zip(sctx, v):
                        add(task, s, kv, sp, path)
            else:
                harvest_obj(v, task, path, sp, sctx)
    elif isinstance(o, list):
        for v in o:
            harvest_obj(v, task, path, stratpath + '/[]', sources_ctx)


IMPLIED = []  # strategy-implied k (no literal k field): greedy removed/last, exhaustive subsets, tighten_all, removal


def harvest_implied(o, path):
    task = o.get('task')
    allsrc = [e['source'] for e in o.get('removal', []) if isinstance(e, dict)]
    for e in o.get('removal', []) or []:
        if isinstance(e, dict) and e.get('resolved'):
            IMPLIED.append((task, e['source'], 0.0, '/removal(resolved)', path))
    for g in ('greedy', 'greedy_contrib'):
        G = o.get(g)
        if isinstance(G, dict) and G.get('status') == 'ok':
            for s in G.get('removed', []):
                IMPLIED.append((task, s, 0.0, f'/{g}/removed', path))
            b = G.get('bisect')
            if G.get('last') and isinstance(b, dict) and isinstance(b.get('f_lo'), (int, float)):
                IMPLIED.append((task, G['last'], float(b['f_lo']), f'/{g}/last(bisect.f_lo)', path))
    T = o.get('tighten_all')
    if isinstance(T, dict) and T.get('status') == 'ok' and isinstance(T.get('f_lo'), (int, float)):
        for s in allsrc:
            IMPLIED.append((task, s, float(T['f_lo']), '/tighten_all(f_lo)', path))
    X = o.get('exhaustive')
    if isinstance(X, dict) and X.get('status') == 'ok':
        for sub in X.get('subsets', []):
            for s in sub:
                IMPLIED.append((task, s, 0.0, '/exhaustive/subsets', path))


def read_json_or_jsonl(f):
    if f.endswith('.jsonl'):
        out = []
        for line in open(f, encoding='utf-8'):
            if line.strip() and not line.startswith('#'):
                out.append(json.loads(line))
        return out
    return json.load(open(f, encoding='utf-8'))


def harvest_all():
    files = []
    files += glob.glob(REPO + '/results/rq4_adjust/data/a5/**/*_plan.json', recursive=True)
    files += glob.glob(REPO + '/results/rq4_adjust/data/a5/**/*_runs.jsonl', recursive=True)
    files += glob.glob(REPO + '/results/rq3_score/data/cocome_arr174/*_plan.json')
    files += glob.glob(REPO + '/results/rq3_score/data/cocome_arr174/*_runs.jsonl')
    files += glob.glob(REPO + '/subjects/aadl/gates/G2/records/*/*_plan.json')
    files += glob.glob(REPO + '/subjects/aadl/gates/G2/records/*/*_runs.jsonl')
    gs = [f for f in glob.glob(REPO + '/results/rq4_adjust/data/global_search/**/*', recursive=True) if os.path.isfile(f)]
    skipped = []
    for f in gs:
        bn = os.path.basename(f)
        if bn.endswith('_draws.json') or bn.endswith('_tape.json'):
            skipped.append(rel(f) + ' (random draws / propagation tape, not a reported revision)')
            continue
        if bn.endswith('.json') or bn.endswith('.jsonl'):
            files.append(f)
        elif bn.endswith('.csv'):
            rows = [l for l in open(f, encoding='utf-8') if not l.startswith('#')]
            rd = csv.DictReader(rows)
            if rd.fieldnames and 'task' in rd.fieldnames and 'k' in rd.fieldnames:
                for row in rd:
                    try:
                        kd = json.loads(row['k'])
                    except Exception:
                        continue
                    if isinstance(kd, dict):
                        for s, kv in kd.items():
                            add(row['task'], s, kv, f"/csv k (mode={row.get('mode', '')})", rel(f))
            else:
                skipped.append(rel(f) + ' (no task/k columns)')
        else:
            skipped.append(rel(f) + ' (not json/csv)')
    for f in files:
        d = read_json_or_jsonl(f)
        recs = d['tasks'] if isinstance(d, dict) and 'tasks' in d else (d if isinstance(d, list) else [d])
        for o in recs:
            harvest_obj(o, None, rel(f))
            if f.endswith('_runs.jsonl') and isinstance(o, dict):
                harvest_implied(o, rel(f))
    # library
    libf = REPO + '/results/library/v018/run_full_revisions.csv'
    lib_rows = [l for l in open(libf, encoding='utf-8') if not l.startswith('#')]
    nlib = 0
    for row in csv.DictReader(lib_rows):
        try:
            kv = float(row['k'])
        except ValueError:
            continue
        for s in row['sources'].split(';'):
            add('library:' + row['system_key'], s.strip(), kv, '/run_full_revisions.k', rel(libf))
            nlib += 1
    return skipped, nlib


# ---------------------------------------------------------------- library constraint-field check
def library_check():
    base = REPO + '/results/library/v018'
    bad_keys = {'zonotope', 'A', 'b', 'G', 'Aeq', 'beq', 'constraint', 'constraints', 'eqs', 'R'}
    hits = []
    nj = 0
    for f in glob.glob(base + '/**/*.json', recursive=True):
        nj += 1
        d = json.load(open(f, encoding='utf-8'))
        stack = [(d, '')]
        while stack:
            o, p = stack.pop()
            if isinstance(o, dict):
                for k, v in o.items():
                    if k in bad_keys:
                        hits.append((rel(f), p + '/' + k))
                    stack.append((v, p + '/' + k))
            elif isinstance(o, list):
                stack.extend((v, p + '/[]') for v in o)
    tasks = json.load(open(base + '/tasks.json', encoding='utf-8'))
    tkeys = sorted({k for t in tasks for k in t})
    csvh = {}
    for f in glob.glob(base + '/**/*.csv', recursive=True):
        with open(f, encoding='utf-8') as fh:
            for line in fh:
                if not line.startswith('#'):
                    csvh[rel(f)] = line.strip()
                    break
    csv_hits = {f: h for f, h in csvh.items() if re.search(r'(^|,)(A|b|G|zonotope|constraint\w*|rhs)(,|$)', h)}
    rows = list(csv.DictReader(open(base + '/sources_intervals.csv', encoding='utf-8')))
    nondeg = sum(1 for r in rows if float(r['upper']) > float(r['lower']))
    return dict(json_files=nj, constraint_key_hits=hits, tasks_json_keys=tkeys, n_tasks=len(tasks),
                csv_header_hits=csv_hits, sources_intervals_rows=len(rows), sources_nondegenerate=nondeg)


# ---------------------------------------------------------------- main
def main():
    tm = load_task_map()
    skipped, nlib = harvest_all()
    # index revisions by (sid, symbol)
    sid_files = {}  # sid -> list of (file)
    elements = []
    for subj, f in subject_files():
        try:
            d = json.load(open(f, encoding='utf-8'))
        except Exception as e:
            print('unreadable', f, e)
            continue
        for sid, el in iter_elements(d):
            sid_files.setdefault(sid, set()).add(rel(f))
            elements.append((subj, rel(f), sid, el))

    def map_rev(lst):
        idx, unmapped = {}, {}
        for task, src, k, strat, path in lst:
            sid, fbase = sid_of_task(task, tm) if task else (None, None)
            files = sid_files.get(sid, set())
            if fbase:
                files = {f for f in files if os.path.basename(f) == fbase} or files
            if not files:
                unmapped.setdefault(task, set()).add(path)
                continue
            for f in files:
                idx.setdefault((f, sid, src), []).append((k, strat, path, task))
        return idx, unmapped

    idx_lit, unm_lit = map_rev(REV)
    idx_imp, unm_imp = map_rev(IMPLIED)

    rows_all, rows_c = [], []
    for subj, f, sid, el in elements:
        z = el['uncertainty']['zonotope']
        Gm = as_matrix(z.get('G'))
        n = max((len(r) for r in Gm), default=0)
        nonzeroG = any(v != 0 for r in Gm for v in r)
        Am = as_matrix(z.get('A')) if z.get('A') not in (None, []) else []
        if Am and not isinstance(z.get('A')[0], list):
            Am = [list(z['A'])]
        b = as_vec(z.get('b'))
        sym = el.get('symbol', el.get('name', el.get('id')))
        lit = [r for r in idx_lit.get((f, sid, sym), []) if r[0] < 1 - TOL_K]
        imp = [r for r in idx_imp.get((f, sid, sym), []) if r[0] < 1 - TOL_K]
        rec = dict(subject=subj, file=f, scenario=sid, element=sym, element_id=el.get('id'),
                   n_generators=n, n_constraint_rows=len(Am), source=nonzeroG,
                   A_nontrivial=any(v != 0 for r in Am for v in r), b_nonzero=any(v != 0 for v in b),
                   revised_literal=bool(lit), revised_implied=bool(imp),
                   rev_records=sorted({f'{p}{s}' for _, s, p, _ in lit}) + sorted({f'{p}{s}[implied]' for _, s, p, _ in imp}),
                   rev_kmin=min([r[0] for r in lit + imp], default=None))
        rows_all.append(rec)
        if nonzeroG and Am:
            if len(b) != len(Am) or any(len(r) != n for r in Am):
                rec.update(verdict='undecided', summary=f'shape mismatch A {len(Am)}x{[len(r) for r in Am]} b {len(b)} G {n}', lp='n/a')
            else:
                v, s, lps = decide(Gm, Am, b)
                rec.update(verdict=v, summary=s, lp=lps)
            rows_c.append(rec)

    with open(os.path.join(OUT, 'center_check.csv'), 'w', newline='', encoding='utf-8') as fh:
        w = csv.writer(fh)
        w.writerow(['subject', 'file', 'scenario', 'element', 'element_id', 'n_generators', 'n_constraint_rows',
                    'A_nontrivial', 'b_nonzero', 'lp_status', 'verdict', 'exact_witness_or_certificate',
                    'revised_in_reported_revision', 'revised_by_literal_k_field', 'revised_only_by_strategy_implied_k',
                    'min_k', 'record_paths'])
        for r in rows_c:
            w.writerow([r['subject'], r['file'], r['scenario'], r['element'], r['element_id'], r['n_generators'],
                        r['n_constraint_rows'], r['A_nontrivial'], r['b_nonzero'], r['lp'], r['verdict'], r['summary'],
                        'yes' if (r['revised_literal'] or r['revised_implied']) else 'no',
                        'yes' if r['revised_literal'] else 'no',
                        'yes' if (r['revised_implied'] and not r['revised_literal']) else 'no',
                        '' if r['rev_kmin'] is None else repr(r['rev_kmin']), ' | '.join(r['rev_records'])])

    # summary per subject
    subj_order = []
    for s, _ in subject_files():
        if s not in subj_order:
            subj_order.append(s)
    summ = {}
    for s in subj_order:
        A = [r for r in rows_all if r['subject'] == s]
        C = [r for r in rows_c if r['subject'] == s]
        summ[s] = dict(
            files=len({f for ss, f in subject_files() if ss == s}),
            zonotope_elements=len(A), sources=sum(r['source'] for r in A),
            constrained=len(C), constrained_A_nontrivial=sum(r['A_nontrivial'] for r in C),
            constrained_b_nonzero=sum(r['b_nonzero'] for r in C),
            passed=sum(r['verdict'] == 'pass' for r in C), failed=sum(r['verdict'] == 'fail' for r in C),
            undecided=sum(r['verdict'] == 'undecided' for r in C),
            pass_revised_any=sum(r['verdict'] == 'pass' and (r['revised_literal'] or r['revised_implied']) for r in C),
            pass_revised_literal_k=sum(r['verdict'] == 'pass' and r['revised_literal'] for r in C),
            pass_revised_nontrivialA=sum(r['verdict'] == 'pass' and r['A_nontrivial'] and (r['revised_literal'] or r['revised_implied']) for r in C),
            sources_revised_any=sum(r['source'] and (r['revised_literal'] or r['revised_implied']) for r in A),
        )
    lib = library_check()
    known = {(r['file'], r['scenario'], r['element']) for r in rows_all}
    unmatched_names = sorted({f'{key[0]}::{key[1]}::{key[2]}' for idx in (idx_lit, idx_imp) for key in idx if key not in known})
    witness_kinds = {}
    for r in rows_c:
        kname = r['summary'].split(':')[0]
        witness_kinds[kname] = witness_kinds.get(kname, 0) + 1
    revised_nontrivial = [(r['subject'], r['file'], r['scenario'], r['element'], r['revised_literal'], r['revised_implied'], r['rev_kmin'], r['rev_records'])
                          for r in rows_c if r['A_nontrivial']]
    out = dict(per_subject=summ, library_v018=lib, library_revision_entries=nlib,
               revision_entries_literal=len(REV), revision_entries_implied=len(IMPLIED),
               unmapped_tasks_literal={k: sorted(v) for k, v in unm_lit.items()},
               unmapped_tasks_implied={k: sorted(v) for k, v in unm_imp.items()},
               skipped_global_search_files=skipped,
               revised_names_not_matching_any_element_symbol=unmatched_names,
               witness_kinds=witness_kinds,
               failures=[(r['subject'], r['file'], r['scenario'], r['element'], r['verdict'], r['summary'], r['revised_literal'] or r['revised_implied'], r['rev_records']) for r in rows_c if r['verdict'] != 'pass'],
               nontrivially_constrained=revised_nontrivial,
               lp_status_counts={s: sum(r['lp'] == s for r in rows_c) for s in {r['lp'] for r in rows_c}})
    json.dump(out, open(os.path.join(OUT, 'summary.json'), 'w', encoding='utf-8'), indent=1, default=str)
    print(json.dumps(out, indent=1, default=str))


if __name__ == '__main__':
    main()
