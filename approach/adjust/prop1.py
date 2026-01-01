"""Proposition 1 as restated in the paper (amendment A4b, user 2026-10-02; replaces the A4 rule).

Every row of Xi_e carries an origin, exported by mmscore.state.system:
- 'own': a source's own declared rows (factor space);
- 'correlation': a declared correlation (factor space);
- 'equation': a joint-equation row on generator coefficients.

Merged condition (i):
- own and correlation rows are unchanged by any revision (paper Sec. 4.5), so a source that
  appears in no generator-coefficient row may be removed (k_s = 0);
- an equation row that touches no revised source (k_s < 1) passes, whatever its rhs;
- an equation row that touches a revised source must have rhs 0, and every non-zero
  coefficient must be scaled by one common factor c > 0. A touched unrevised source (factor 1)
  or a lambda column (held at 1) next to a revised source fails.
Condition (ii), no nonlinear relation on a revised path, is the lambda check made elsewhere.
Any failing row makes the verdict undecided_architecture.

Columns owned by the remainder block ('lambda:<key>', or '@lambda' in the U/M fixtures) are
held (k = 1) and are not sources.
"""
from fractions import Fraction as Fr

FACTOR_SPACE = ('own', 'correlation')


def is_lambda(o):
    return o.startswith('lambda:') or o == '@lambda'


def _rows(sys):
    """Return (rows, rhs, origin, owner) from a sys record (sys_export / p3_info)."""
    own = sys['owner'] if isinstance(sys['owner'], list) else [sys['owner']]
    R = sys.get('R') or []                               # a cell of rows: each row a list, or a
    R = R if isinstance(R, list) else [R]                # scalar when one column is used
    R = [r if isinstance(r, list) else [r] for r in R]
    if any(len(r) != len(own) for r in R):
        raise ValueError('row length != number of columns')
    rhs = sys.get('rhs')
    rhs = [] if rhs is None else (rhs if isinstance(rhs, list) else [rhs])
    org = sys.get('origin')
    if org is None:
        raise KeyError('origin')                         # no origin export: cannot be checked
    org = org if isinstance(org, list) else [org]
    if not (len(R) == len(rhs) == len(org)):
        raise ValueError('rows %d, rhs %d, origin %d' % (len(R), len(rhs), len(org)))
    return R, rhs, org, own


def touched(row, own):
    return sorted({own[j] for j, v in enumerate(row) if v != 0 and not is_lambda(own[j])})


def lam_touched(row, own):
    return any(v != 0 and is_lambda(own[j]) for j, v in enumerate(row))


def classify(sys):
    """Return one dict per row: origin, touched sources, whether it touches a lambda column, rhs."""
    R, rhs, org, own = _rows(sys)
    return [dict(row=i, origin=org[i], sources=touched(R[i], own), lam=lam_touched(R[i], own), rhs=rhs[i])
            for i in range(len(R))]


def check_revision(sys, k):
    """Return the failing rows for one revision k ({source: k}; unlisted sources stay at 1)."""
    fail = []
    for r in classify(sys):
        if r['origin'] in FACTOR_SPACE:
            continue
        kk = {s: Fr(k.get(s, 1.0)) for s in r['sources']}
        if not any(v < 1 for v in kk.values()):
            continue                                     # no revised source in this row
        why = []
        if Fr(r['rhs']) != 0:
            why.append('rhs != 0')
        if r['lam']:
            why.append('lambda column (unscaled) next to a revised source')
        if len(set(kk.values())) > 1:
            why.append('no common factor')
        elif min(kk.values()) == 0:
            why.append('common factor 0')
        if why:
            fail.append(dict(r, k={s: float(v) for s, v in kk.items()}, why='; '.join(why)))
    return fail


def check_box(sys, k_min):
    """Return the rows that can fail for some k in the box (for an unrealizable verdict).

    k_min maps each source to its lower bound; an unlisted source is held at k = 1, as in the
    run. An equation row that touches a revisable source (k_min < 1) fails if its rhs != 0,
    if it has another non-zero column (a second source or a lambda column), or if that source's
    k_min is 0.
    """
    fail = []
    for r in classify(sys):
        if r['origin'] in FACTOR_SPACE:
            continue
        free = [s for s in r['sources'] if Fr(k_min.get(s, 1.0)) < 1]
        if not free:
            continue
        why = []
        if Fr(r['rhs']) != 0:
            why.append('rhs != 0')
        if len(r['sources']) > 1:
            why.append('%d sources, %d revisable' % (len(r['sources']), len(free)))
        if r['lam']:
            why.append('lambda column next to a revisable source')
        if any(Fr(k_min.get(s, 1.0)) == 0 for s in free):
            why.append('k_min = 0: the factor can reach 0')
        if why:
            fail.append(dict(r, why='; '.join(why)))
    return fail
