"""Independent expected values for the AADL subjects, without the CAUSA code.

usage: python -I tools/aadl/oracle.py <folder of tools/aadl/fetch.sh> [subject ...]

Reads the emitted scenario JSON (variant A: <s>_mms.json, variant B: <s>_mms_B.json) and rules.json and
computes, per rule: the delivered interval D_e of the scoped element by interval arithmetic over the affine
equations (intermediate elements substituted), its half-width r_e, the verdict, the per-source contributions
|coefficient| x half-width (exact for these separable sums: r_e = sum of the contributions), and the cross-view
flag. Agreement (variant A, end-to-end rules): D_e against the OSATE rules re-implemented in tools/aadl/latency.py,
run directly on the AADL sources, rounded to 1e-3 ms as OSATE does (OSATE itself not run; REPORT.md).

Also writes subjects/aadl/expected_revisions.csv (follow-up step 4): for every violated mag_arr rule, the best
single removal and the least-total-tightening revision of Eq. (8), min sum(1 - k_s) s.t. sum c_s k_s <= eps,
0 <= k_s <= 1. With one separable constraint the LP optimum keeps the smallest contributions at k = 1 and cuts
the largest first (a fractional knapsack): sources in decreasing order of contribution are set to k = 0 until
the remainder fits, the last one is scaled to meet the bound exactly.
Writes the CAUSA task files (both variants) and the RQ1 audit inputs.
"""
import csv
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
ROOT = os.path.abspath(os.path.join(HERE, '..', '..'))
sys.path.insert(0, os.path.join(ROOT, 'approach', 'audit'))

FIELDS = ['subject', 'variant', 'scenario', 'rule_type', 'flow', 'element', 'rule', 'kind', 'lo', 'hi', 'r_e',
          'bound', 'verdict', 'excess', 'top_source', 'top_source_view', 'top_share', 'shares',
          'semantics_derived_share', 'scoped_view', 'cross_view', 'enclosure', 'order_dependent', 'order_assumed',
          'osate_min', 'osate_max', 'req_lo', 'min_below_req_lo', 'oracle', 'agreement']
REV_FIELDS = ['subject', 'variant', 'scenario', 'rule', 'element', 'r_e', 'eps', 'n_sources', 'contributions',
              'best_single_source', 'best_single_view', 'r_e_after_best_single', 'best_single_resolves',
              'resolving_single_removals', 'least_revision_k', 'least_revision_total_cut', 'least_revision_n_revised',
              'least_revision_views', 'r_e_after_least_revision', 'order_dependent']


def flatten(s, tid):
    """target id -> ({source symbol: (coef, view, semantics_derived, lo, hi)}, constant, scoped view)"""
    el = {e['id']: (m['id'], e) for m in s['models'] for e in m['elements']}
    eqs = {}
    for r in s['consistency_relations']:
        if r['operator'] == 'affine':
            eqs.setdefault(r['to_element_id'], []).append(r)

    def walk(t, w, acc, const):
        rel = eqs[t]
        assert len({r['expression'] for r in rel}) == 1
        for r in rel:
            a = w * r['affine_coeff']
            const[0] += w * r['affine_offset']
            src = r['from_element_id']
            if src in eqs:
                walk(src, a, acc, const)
                continue
            view, e = el[src]
            if 'uncertainty' in e:
                x0, x1 = e['uncertainty']['min'], e['uncertainty']['max']
            else:
                x0 = x1 = e['fixed_value']
            sym = e['symbol']
            if sym in acc:
                c = acc[sym]
                acc[sym] = (c[0] + a,) + c[1:]
            else:
                acc[sym] = (a, view, e['classification']['uncertainty_category'] == 'semantics_derived', x0, x1)
    acc, const = {}, [0.0]
    walk(tid, 1.0, acc, const)
    return acc, const[0], el[tid][0]


def interval(s, target_id):
    """(lo, hi, {source: (contribution, view, semantics_derived)}, scoped view)"""
    acc, const, view = flatten(s, target_id)
    lo = hi = const
    contrib = {}
    for sym, (a, v, d, x0, x1) in acc.items():
        lo += min(a * x0, a * x1)
        hi += max(a * x0, a * x1)
        if x1 > x0 and a != 0:
            contrib[sym] = (abs(a) * (x1 - x0) / 2, v, d)
    return lo, hi, contrib, view


def least_revision(contrib, eps):
    """Eq. (8) for a separable sum: fractional knapsack, largest contributions cut first (ties by name)"""
    order = sorted(contrib.items(), key=lambda kv: (-kv[1][0], kv[0]))
    rest = sum(c for c, _, _ in contrib.values())
    k = {}
    for sym, (c, _, _) in order:
        if rest <= eps + 1e-15:
            break
        if rest - c >= eps:
            k[sym] = 0.0
            rest -= c
        else:
            k[sym] = (c - (rest - eps)) / c
            rest = eps
    return k, rest


def run(subject, src):
    d = os.path.join(ROOT, 'subjects', 'aadl', subject)
    S = {}
    for fn in (f'{subject}_mms.json', f'{subject}_mms_B.json'):
        for s in json.load(open(os.path.join(d, fn), encoding='utf-8')):
            S[s['scenario_id']] = (s, fn)
    rules = json.load(open(os.path.join(d, 'rules.json'), encoding='utf-8'))
    engine = osate_totals(subject, src)
    rows, revs, tasks = [], [], []
    for rr in rules:
        s, fn = S[rr['scenario']]
        sym = rr['element']
        lo, hi, contrib, view = interval(s, 'e_' + sym)
        r_e = (hi - lo) / 2
        tot = sum(c for c, _, _ in contrib.values())
        assert abs(tot - r_e) < 1e-9 * max(1.0, r_e), (rr, tot, r_e)
        flow = (rr['owner'] + '.' if rr['owner'] and rr['rule_type'] == 'end_to_end' else '') + rr['etef']
        if rr['rule_type'] == 'end_to_end' and rr['variant'] == 'A':
            omin, omax = engine[(rr['scenario'], rr['owner'], rr['etef'])]
            agree = abs(round(lo, 3) - round(omin, 3)) <= 1e-3 and abs(round(hi, 3) - round(omax, 3)) <= 1e-3
            agreement = 'agree' if agree else 'DISAGREE'
        elif rr['rule_type'] == 'budget':
            omin = omax = ''
            same = (rr['variant'] == 'B' or
                    (abs(lo - rr['engine_lo']) <= 1e-9 * max(1, abs(lo)) and abs(hi - rr['engine_hi']) <= 1e-9 * max(1, hi)))
            agreement = ('n/a: OSATE computes no realised value for a flow spec it expands'
                         + ('' if same else '; JSON DIFFERS from the engine sum'))
        else:
            omin = omax = ''
            agreement = 'n/a: variant B is not an OSATE quantity'
        order = sorted(contrib.items(), key=lambda kv: (-kv[1][0], kv[0]))
        shares = ';'.join(f'{k}={c / r_e:.4f}' for k, (c, _, _) in order) if r_e > 0 else ''
        sd = sum(c for c, _, d_ in contrib.values() if d_) / r_e if r_e > 0 else 0.0
        top = order[0] if order else None
        for rule in rr['rules']:
            bound, val = (rule['limit'], hi) if rule['kind'] == 'limit_hi' else (rule['eps'], r_e)
            violated = val > bound
            src_views = {v for _, (c, v, _) in contrib.items() if c > 0}
            rid = rule['id'] if rr['variant'] == 'A' else rule['id'].replace(rr['scenario'][:-2] + '/', rr['scenario'] + '/', 1)
            rows.append(dict(subject=subject, variant=rr['variant'], scenario=rr['scenario'], rule_type=rr['rule_type'],
                             flow=flow, element=sym, rule=rid,
                             kind='valhi' if rule['kind'] == 'limit_hi' else 'mag_arr', lo=r6(lo), hi=r6(hi),
                             r_e=r6(r_e), bound=bound, verdict='violated' if violated else 'satisfied',
                             excess=r6(val - bound) if violated else '', top_source=top[0] if top else '',
                             top_source_view=top[1][1] if top else '',
                             top_share=f'{top[1][0] / r_e:.4f}' if top and r_e > 0 else '', shares=shares,
                             semantics_derived_share=f'{sd:.4f}', scoped_view=view,
                             cross_view=('yes' if violated and (src_views - {view}) else ('no' if violated else '')),
                             enclosure='yes' if rr['enclosure'] else 'no',
                             order_dependent='1' if rr.get('order_dependent') else '0', order_assumed='0',
                             osate_min=r6(round(omin, 3)) if omin != '' else '',
                             osate_max=r6(round(omax, 3)) if omax != '' else '', req_lo=rr['req_lo'],
                             min_below_req_lo='yes' if lo < rr['req_lo'] else 'no',
                             oracle='interval arithmetic on the scenario JSON (tools/aadl/oracle.py)',
                             agreement=agreement))
            t = {'id': f'aadl/{subject}/{rid}', 'file': f'subjects/aadl/{subject}/{fn}', 'sid': rr['scenario'],
                 'element': sym, 'kind': rule['kind'], 'rule_element': sym, 'variant': rr['variant'],
                 'rule_type': rr['rule_type'],
                 'declared_by': f'authored: {rr["req_property"]} => {rr["req_lo"]:g} .. {rr["req_hi"]:g} ms '
                                f'({rr["req_file"]}:{rr["req_line"]})', 'violated_by_oracle': violated}
            t['limit' if rule['kind'] == 'limit_hi' else 'eps'] = bound
            tasks.append(t)
            if rule['kind'] == 'mag' and violated:
                revs.append(revision_row(subject, rr, rid, sym, r_e, bound, contrib))
    with open(os.path.join(d, 'tasks_all.json'), 'w', encoding='utf-8', newline='\n') as f:
        json.dump(tasks, f, indent=1)
    with open(os.path.join(d, 'tasks_violated.json'), 'w', encoding='utf-8', newline='\n') as f:
        json.dump([t for t in tasks if t['violated_by_oracle']], f, indent=1)
    audit_inputs(subject, S, rules, d)
    return rows, revs


def revision_row(subject, rr, rid, sym, r_e, eps, contrib):
    order = sorted(contrib.items(), key=lambda kv: (-kv[1][0], kv[0]))
    best, (cb, vb, _) = order[0]
    resolving = [k for k, (c, _, _) in order if r_e - c <= eps]
    k, after = least_revision(contrib, eps)
    return dict(subject=subject, variant=rr['variant'], scenario=rr['scenario'], rule=rid, element=sym, r_e=r6(r_e),
                eps=eps, n_sources=len(contrib),
                contributions=';'.join(f'{s}={r6(c)}({v})' for s, (c, v, _) in order),
                best_single_source=best, best_single_view=vb, r_e_after_best_single=r6(r_e - cb),
                best_single_resolves='yes' if r_e - cb <= eps else 'no',
                resolving_single_removals=';'.join(resolving),
                least_revision_k=';'.join(f'{s}={r6(x)}' for s, x in k.items()),
                least_revision_total_cut=r6(sum(1 - x for x in k.values())),
                least_revision_n_revised=len(k),
                least_revision_views=';'.join(sorted({contrib[s][1] for s in k})),
                r_e_after_least_revision=r6(after), order_dependent='1' if rr.get('order_dependent') else '0')


def audit_inputs(subject, S, rules, d):
    """RQ1 audit input per scenario and variant (approach/audit/v2_to_audit.convert_scenario, arriving reading);
    only mag rules: the audit has no valhi atom"""
    from v2_to_audit import convert_scenario
    os.makedirs(os.path.join(d, 'audit'), exist_ok=True)
    for sid, (s, fn) in S.items():
        spec = [(r['id'] if rr['variant'] == 'A' else r['id'] + '_b', rr['element'], 'mag', r['eps'])
                for rr in rules if rr['scenario'] == sid for r in rr['rules'] if r['kind'] == 'mag']
        if not spec:
            continue
        arch = convert_scenario(s, spec, 'arr', sid, f'subjects/aadl/{subject}/{fn}')
        with open(os.path.join(d, 'audit', f'{sid}.json'), 'w', encoding='utf-8', newline='\n') as f:
            json.dump(arch, f, indent=1)


def osate_totals(subject, src):
    """OSATE's actual min/max per ETEF from the AADL sources via the engine (not via the JSON)"""
    import extract
    from instance import Model, Instance
    from latency import Analysis, Excluded
    cfg = extract.SUBJECTS[subject]
    files = [(os.path.join(src, extract.EX, f), f) for f in cfg['files']]
    files.append((os.path.join(src, extract.BASE_TYPES[0]), 'osate2'))
    m = Model(files)
    out = {}
    pk = [p for p in m.packages.values() if p['file'] != 'osate2']
    if cfg.get('root_packages'):
        pk = [p for p in pk if p['name'].lower() in cfg['root_packages']]
    for p in pk:
        for c in p['classifiers']:
            if not (c['impl'] and c['category'] == 'system'):
                continue
            sid = f'aadl_{subject}_{c["name"].replace(".", "_")}'.lower()
            I = Instance(m, c['name'], p['name'])
            A = Analysis(I, lambda a, ci: '')
            try:
                per = [(ci, e, A.analyse(ci, e)[1]) for ci, e in I.all_etefs()]
                A.fill_bus_queuing([x[2] for x in per])
                for x in per:
                    A.resolve_sampling(x[2])
            except (Excluded, NotImplementedError, KeyError):
                continue
            for ci, e, contribs in per:
                lo = sum(t[1] * A.E.el[t[0]]['lo'] for c in contribs for t in c['terms'])
                hi = sum(t[1] * A.E.el[t[0]]['hi'] for c in contribs for t in c['terms'])
                out[(sid, ci.pathstr(), e['name'])] = (lo, hi)
    return out


def r6(x):
    return float(f'{x:.9g}')


def write(path, rows, fields):
    with open(path, 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=fields, lineterminator='\n')
        w.writeheader()
        for r in rows:
            w.writerow(r)


def main(src, *subjects):
    import extract
    subjects = subjects or [s for s in extract.SUBJECTS
                            if os.path.isfile(os.path.join(ROOT, 'subjects', 'aadl', s, 'rules.json'))
                            and json.load(open(os.path.join(ROOT, 'subjects', 'aadl', s, 'rules.json')))]
    rows, revs = [], []
    for s in subjects:
        r, v = run(s, src)
        rows += r
        revs += v
    write(os.path.join(ROOT, 'subjects', 'aadl', 'expected.csv'), rows, FIELDS)
    write(os.path.join(ROOT, 'subjects', 'aadl', 'expected_revisions.csv'), revs, REV_FIELDS)
    from collections import Counter
    print(len(rows), 'rule rows;', Counter((r['variant'], r['verdict']) for r in rows),
          Counter(r['agreement'][:5] for r in rows), len(revs), 'revision rows')


if __name__ == '__main__':
    main(*sys.argv[1:])
