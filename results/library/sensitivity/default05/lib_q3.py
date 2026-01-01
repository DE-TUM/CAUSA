"""Unrealizable library groups (LibraryCorpus 3e5ed1fa): why they are unrealizable, the k_min sensitivity (k_min halved,
a tenth, one tolerance class finer) and the relative excess of each group's witness rule at k = k_min. Rebuilds the
per-rule rows of run_full.py from this folder (same inputs, same arithmetic) and evaluates them exactly with
Fractions; every double is read as its exact binary value, as in run_full.py. Moved here from a review scratchpad
(2026-10-24; was Fraction(repr(.)) there, results unchanged). Writes lib_q3.csv; prints the summary (lib_q3.out).
usage: python -B lib_q3.py > lib_q3.out"""
import csv, json, os, hashlib
from collections import defaultdict, Counter
from fractions import Fraction as Fr

V = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.dirname(os.path.abspath(__file__))
for line in open(os.path.join(V, 'frozen.sha256'), encoding='utf-8'):
    if line.startswith('frozen'):
        continue
    h, name = line.split()
    assert hashlib.sha256(open(os.path.join(V, name.lstrip('*')), 'rb').read()).hexdigest() == h, name

rows_csv = lambda p: list(csv.DictReader(l for l in open(os.path.join(V, p), encoding='utf-8') if not l.startswith('#')))
F = lambda v: Fr(float(v))  # noqa: E731  the exact binary value of the double
Q = json.load(open(os.path.join(V, 'quantities.json'), encoding='utf-8'))['quantities']
T = json.load(open(os.path.join(V, 'tasks.json'), encoding='utf-8'))
att = {(int(r['id']), r['run']): r for r in rows_csv('mq_attr.csv')}
req = {(r['library'], r['system_key'], r['quantity']): r for r in rows_csv('run_full_requirements.csv')}
KM = {(r['library'], r['system_key'], r['source']): r for r in rows_csv('kmin.csv')}
kmin = {k: Fr(r['k_min_exact']) for k, r in KM.items()}
CHORD = [(Fr(i, 20), Fr(i + 1, 20)) for i in range(20)]
G = json.load(open(os.path.join(V, 'run_full_groups.json'), encoding='utf-8'))
print('groups', len(G))                                   # 96 in v018; a sensitivity variant has its own count
UG = [g for g in G if g['verdict'] == 'unrealizable']

item = {}
for t, x in zip(T, Q):
    rq = req[(x['library'], x['system_key'], x['quantity'])]
    if not rq['rule_id']:
        continue
    r = att[(t['id'], 'full')]
    a = [abs(F(v)) for v in r['coef'].split(';')]
    lam = (F(r['rem_hi']) - F(r['rem_lo'])) / 2
    item[(x['library'], x['system_key'], x['quantity'])] = dict(
        src=t['sources'], a=a, lam=lam, eps=F(rq['bound_halfwidth']), linear=x['linear'] in (True, 'True'),
        gc=F(r['g_c']), val=F(x['value']), rule=rq['rule_id'],
        c0=[(F(l) + F(h)) / 2 for l, h in zip(t['lo'], t['hi'])])


def tfun(u):
    return max([Fr(0)] + [(a0 + a1) * u - a0 * a1 for a0, a1 in CHORD])


def lhs(z, k):
    """row of Eq. 8 at scale vector k (dict source->k): sum a_s k_s + lam * t(max k_s) (nonlinear)."""
    s = sum(a * k[q] for a, q in zip(z['a'], z['src']))
    if not z['linear']:
        s += z['lam'] * tfun(max(k[q] for q in z['src']))
    return s


def rho_star(z, k):
    """exact sup{rho >= 0 : lhs(z, rho*k) <= eps} (lhs is increasing, piecewise linear in rho)."""
    S = sum(a * k[q] for a, q in zip(z['a'], z['src']))
    if z['linear'] or z['lam'] == 0:
        return z['eps'] / S
    K = max(k[q] for q in z['src'])
    for a0, a1 in CHORD + [(Fr(1), Fr(21, 20))] * 0:
        lo_r, hi_r = a0 / K, a1 / K           # rho range of this chord segment
        # f(rho) = S rho + lam ((a0+a1) K rho - a0 a1)
        slope, icpt = S + z['lam'] * (a0 + a1) * K, -z['lam'] * a0 * a1
        r = (z['eps'] - icpt) / slope
        if lo_r <= r <= hi_r:
            return r
    raise RuntimeError('rho* beyond u = 1')


# ISO 2768-1 Table 1 (mm): classes f, m, c for the size bands used by kmin.py
ISO = {'f': [(0.5, 3, '0.05'), (3, 6, '0.05'), (6, 30, '0.1'), (30, 120, '0.15'), (120, 400, '0.2'), (400, 1000, '0.3'), (1000, 2000, '0.5')]}
IEC_LADDER = [Fr(1, 1000), Fr(2, 1000), Fr(5, 1000), Fr(1, 100), Fr(2, 100), Fr(5, 100), Fr(10, 100), Fr(20, 100)]  # B C D F G J K M
REL = {'Ohm': Fr(1, 100), 'F': Fr(2, 100), 'H': Fr(5, 100)}


def kmin_finer(key):
    """k_min one class FINER (next smaller k_min on the source's own ladder); None = no finer class exists."""
    r = KM[key]
    km = kmin[key]
    if r['unit'] in REL and not int(r['capped_at_1']):
        tol = REL[r['unit']]
        nxt = IEC_LADDER[IEC_LADDER.index(tol) - 1]
        return km * nxt / tol
    return None   # ISO 2768-1 class f is the finest class; 'no tighter standard class: 0.1' has no ladder


out, res = [], []
for g in UG:
    zs = [item[(g['L'], g['key'], q)] for q in g['quantities']]
    k0 = {s: kmin[(g['L'], g['key'], s)] for s in g['srcs']}
    kz = {s: Fr(0) for s in g['srcs']}
    fail_kmin = [z for z in zs if lhs(z, k0) > z['eps']]
    fail_zero = [z for z in zs if lhs(z, kz) > z['eps']]
    eps_pos = all(z['eps'] > 0 for z in zs)
    centre_off = [z for z in zs if abs(z['gc'] - z['val']) > z['eps']]
    rho = min(rho_star(z, k0) for z in zs)
    excess = max((lhs(z, k0) - z['eps']) / z['eps'] for z in zs)   # witness: relative excess at k_min
    # finer-class relaxation
    kf = {}
    for s in g['srcs']:
        f = kmin_finer((g['L'], g['key'], s))
        kf[s] = k0[s] if f is None else f
    relaxable = [s for s in g['srcs'] if kmin_finer((g['L'], g['key'], s)) is not None]
    fail_finer = [z for z in zs if lhs(z, kf) > z['eps']]
    # variants by uniform scaling of k_min
    st = {}
    for nm, fac in (('half', Fr(1, 2)), ('tenth', Fr(1, 10))):
        st[nm] = sum(lhs(z, {s: v * fac for s, v in k0.items()}) > z['eps'] for z in zs)
    # default-0.1 sources set to 0 (no ladder) with class-f sources unchanged
    kd = {s: (Fr(0) if KM[(g['L'], g['key'], s)]['basis'].startswith('no tighter') else k0[s]) for s in g['srcs']}
    fail_d0 = sum(lhs(z, kd) > z['eps'] for z in zs)
    bases = Counter(KM[(g['L'], g['key'], s)]['basis'].split(' (')[0] for s in g['srcs'])
    res.append(dict(gid=g['gid'], n=len(zs), n_src=len(g['srcs']), fail_kmin=len(fail_kmin), fail_zero=len(fail_zero),
                    eps_pos=eps_pos, centre_off=len(centre_off), rho_star=rho, relaxable=len(relaxable),
                    fail_finer=len(fail_finer), half=st['half'], tenth=st['tenth'], def0=fail_d0, bases=dict(bases),
                    nl=sum(not z['linear'] for z in zs), excess=excess))

with open(os.path.join(OUT, 'lib_q3.csv'), 'w', newline='', encoding='utf-8') as f:
    w = csv.writer(f)
    w.writerow(['group', 'rules', 'sources', 'nonlinear_rules', 'k_min_bases', 'rules_failing_at_kmin', 'rules_failing_at_k0',
                'centre_offset_gt_eps', 'rho_star_exact', 'rho_star', 'sources_with_finer_class', 'rules_failing_finer_class',
                'rules_failing_kmin_x1/2', 'rules_failing_kmin_x1/10', 'rules_failing_default0', 'witness_relative_excess'])
    for r in res:
        w.writerow([r['gid'], r['n'], r['n_src'], r['nl'], ';'.join('%s:%d' % kv for kv in sorted(r['bases'].items())),
                    r['fail_kmin'], r['fail_zero'], r['centre_off'], str(r['rho_star']), '%.6g' % float(r['rho_star']),
                    r['relaxable'], r['fail_finer'], r['half'], r['tenth'], r['def0'], '%.3g' % float(r['excess'])])
print('unrealizable groups', len(res), 'rules', sum(r['n'] for r in res))
print('every group has >=1 rule failing at k_min:', all(r['fail_kmin'] > 0 for r in res), 'rules failing at k_min', sum(r['fail_kmin'] for r in res))
print('groups failing at k=0 (nominal):', sum(r['fail_zero'] > 0 for r in res), '; all eps>0:', all(r['eps_pos'] for r in res))
print('groups with a rule whose centre value g_c is > eps from nominal:', sum(r['centre_off'] > 0 for r in res))
print('groups still unrealizable, one class finer:', sum(r['fail_finer'] > 0 for r in res), '; groups with any relaxable source:', sum(r['relaxable'] > 0 for r in res))
print('still unrealizable at k_min/2:', sum(r['half'] > 0 for r in res), 'at k_min/10:', sum(r['tenth'] > 0 for r in res),
      'default-0.1 -> 0:', sum(r['def0'] > 0 for r in res))
for r in res:
    print('%-95s n=%2d src=%d nl=%d %s fail@kmin=%d rho*=%.4g' % (r['gid'], r['n'], r['n_src'], r['nl'], r['bases'], r['fail_kmin'], float(r['rho_star'])))
print('witness relative excess at k_min: clear margin (>= 1e-12) %d, within rounding (< 1e-12) %d'
      % (sum(r['excess'] >= Fr(1, 10**12) for r in res), sum(r['excess'] < Fr(1, 10**12) for r in res)))
for r in sorted(res, key=lambda r: r['excess'])[:3]:
    print('  smallest excess %-95s %.3g' % (r['gid'], float(r['excess'])))
