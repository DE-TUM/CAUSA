"""icsa_reconvergence_scenarios v0.2.2 (= v0.2.1 data): reconversion of the 21 strong systems, counts,
RQ3 spec with [inner, outer] brackets. Python only. Run: python v021_pipeline.py [folder ...]"""
import collections, csv, json, os, sys, time, warnings
warnings.filterwarnings('ignore')
from report import *
from graph3_load import *
from bracket import inner_outer
from naive_ia import naive_intervals
from msl_to_mmscore import convert
from validate_json import check

HERE = os.path.dirname(os.path.abspath(__file__))
SPEC = os.path.join(HERE, 'rq3_spec')
OUT = os.path.join(HERE, 'scenarios_json_v021')
OUT2 = os.path.join(HERE, 'scenarios_json_v021_secondary_inferred')
os.makedirs(SPEC, exist_ok=True); os.makedirs(OUT, exist_ok=True); os.makedirs(OUT2, exist_ok=True)
PKG = 'icsa_reconvergence_scenarios_v0.2.2 (sha256 0b945b0eaf7aae80a137470063c1d23f6378ddf1091f50384953ba892498dcec, commit ec7641b)'


def classify(cs):
    net, sab = sum(cs), sum(abs(t) for t in cs)
    if len(cs) >= 2 and sab > 0 and abs(net) <= 1e-9 * sab: return 'exact_cancellation'
    if len(cs) >= 2 and abs(net) < sab * (1 - 1e-9): return 'partial_cancellation'
    if len(cs) >= 2: return 'same_sign'
    return 'single_path'


def dep_ce(s, el):
    """True if the element's value or any upstream value (through depends_on) is consumer-evaluated"""
    seen, st = set(), [el]
    while st:
        x = st.pop()
        if x in seen or x not in s.rows: continue
        seen.add(x)
        if s.vsrc.get(x) == 'consumer-evaluated': return True
        st += [a for a in s.rows[x]['depends_on'].split(';') if a]
    return False


def naive_cols(iv_, b):
    if iv_ is None:
        return dict(naive_ia_lower='', naive_ia_upper='', naive_ia_halfwidth='', naive_over_inner='', naive_over_outer='', naive_encloses_inner='', naive_equals_exact='', naive_encloses_outer='')
    lo, hi = iv_
    hw = max(hi - b['nominal_lo'], b['nominal_hi'] - lo)
    return dict(naive_ia_lower=lo, naive_ia_upper=hi, naive_ia_halfwidth=hw,
                naive_over_inner=(hw / b['inner_hw']) if b['inner_hw'] > 1e-300 else '',
                naive_over_outer=(hw / b['outer_hw']) if b['outer_hw'] > 1e-300 else '',
                naive_encloses_inner=(lo <= b['inner_lower']) and (hi >= b['inner_upper']),
                naive_equals_exact=abs(hw - b['outer_hw']) <= 1e-12 * max(1.0, b['outer_hw']),
                naive_encloses_outer=(lo <= b['outer_lower']) and (hi >= b['outer_upper']))


def struct_pairs(s):
    """consumer rebuild by path counting on role=binding rows only (independent of the numeric model)"""
    nodes = set(s.rows)
    succ = collections.defaultdict(list)
    for n, r in s.rows.items():
        for a in filter(None, r['depends_on'].split(';')):
            if a in nodes: succ[a].append(n)
    roots = [n for n, r in s.rows.items() if r['interval_root'] == 'root']
    out = {}
    for ro in roots:
        cnt = collections.Counter()
        def dfs(x, seen):
            for y in succ.get(x, ()):
                if y in seen: continue
                cnt[y] += 1; dfs(y, seen | {y})
        dfs(ro, {ro})
        for e, k in cnt.items():
            if k >= 2: out[(e, ro)] = k
    reach = set()
    for ro in roots:
        st = [ro]
        while st:
            x = st.pop()
            for y in succ.get(x, ()):
                if y not in reach: reach.add(y); st.append(y)
    return out, roots, reach


def main():
    only = sys.argv[1:]
    P = []                        # per-system records
    tr, at, so, pl, el_status = [], [], [], [], []
    for s in load_all4():
        if only and s.short not in only: continue
        t0 = time.time()
        theirs = {(r['element'], r['root']): int(r['paths'])
                  for r in csv.DictReader(open(os.path.join(s.dir, 'reconvergence.csv'), encoding='utf-8'))}
        sp_, roots, reach = struct_pairs(s)
        rec = dict(folder=s.short, system=s.name, scan_pairs=len(theirs), struct_equal=(sp_ == theirs),
                   roots_total=len(roots), structure_only=s.structure_only, reach_rows=len(reach))
        # non-numeric / non-scalar rows among binding rows reachable from a root
        rec['reach_nonnumeric'] = dict(collections.Counter(s.category[k] for k in reach if s.category[k] != 'numeric'))
        F = None; mine = {}
        if not s.structure_only:
            a, F, R, er, reach_ = analyse(s.name, s=s)
            top = [r for r in F.roots if r in s.top]
            for r in top:
                for e, k in F.unpaths(r).items():
                    if k >= 2: mine[(e, r)] = k
            rec['rel_linear'] = sum(f['affine'] for f in F.frel)
            rec['rel_nonlinear'] = sum(not f['affine'] for f in F.frel)
            rec['rel_edges'] = sum(len(f['uargs']) for f in F.frel)
            rec['rel_inferred'] = sum(1 for f in F.frel if f['target'] in s.inferred)
            mod = {f['target'] for f in F.frel}
            unm = [k for k in reach if s.category[k] == 'numeric' and k not in mod and k not in s.roots_set] if hasattr(s, 'roots_set') else \
                  [k for k in reach if s.category[k] == 'numeric' and k not in mod]
            rec['rel_unmodelled'] = len(unm); rec['unmodelled_rows'] = unm[:20]
        # statuses of the scan's pairs
        for (el, ro), n in sorted(theirs.items()):
            cat = s.category.get(el, ''); sec = ''; why = ''
            if s.structure_only: st = 'structure_only'
            elif cat != 'numeric': st = 'structure_only_nonscalar'
            elif (el, ro) not in mine or mine[(el, ro)] != n: st = 'UNMODELLED'; why = 'no numeric model reproduces the pair'
            elif el in s.inferred: st = 'UNMODELLED'; sec = 'INFERRED'; why = 'string-dependent (VectorGroup)'
            else: st = 'modelled'
            tr.append(dict(system=s.name, folder=s.short, element=el, root=ro, element_id=sym(el), root_id=sym(ro), expected_n_paths=n,
                           rebuilt_structural_n_paths=sp_.get((el, ro), ''), rebuilt_numeric_n_paths=mine.get((el, ro), ''),
                           status=st, in_strict_set=(st == 'modelled'), secondary_reading=sec, unmodelled_reason=why,
                           element_category=cat, value_source=s.vsrc.get(el, '')))
        sts = collections.Counter(x['status'] for x in tr if x['folder'] == s.short)
        secs = collections.Counter(x['secondary_reading'] for x in tr if x['folder'] == s.short)
        rec['pair_status'] = dict(sts); rec['secondary_inferred_pairs'] = secs['INFERRED']
        convertible = (not s.structure_only) and sts['modelled'] > 0
        secondary_only = (not s.structure_only) and (not convertible) and secs['INFERRED'] > 0
        rec['converted'] = convertible; rec['secondary_json_only'] = secondary_only
        if not convertible and not secondary_only:
            rec['reason_not_converted'] = ('structure-only (no compiler values, producer README)' if s.structure_only else
                                            'no scalar reconvergent element: ' + ', '.join(f'{k}:{v}' for k, v in sorted(collections.Counter(
                                                x['element_category'] for x in tr if x['folder'] == s.short).items())))
            P.append(rec); print(f"{s.short:34s} NOT converted: {rec['reason_not_converted']} pairs {dict(sts)} ({time.time()-t0:.0f}s)", flush=True)
            continue
        d = convert(s.name, True, None, F.a.s)
        sym2key = {sym(k): k for k in list(F.U | set(F.roots))}
        for m in d['models']:
            for e in m['elements']:
                k = sym2key.get(e['id'])
                e['value_source'] = ('package:' + s.vsrc[k]) if s.vsrc.get(k) not in ('', 'consumer-evaluated', None) else \
                                    ('consumer-evaluated' if s.vsrc.get(k) == 'consumer-evaluated' else '')
                e['inferred'] = k in s.inferred
        inf_ids = {sym(k) for k in s.inferred}
        for r_ in d['consistency_relations']:
            r_['inferred'] = r_['to_element_id'] in inf_ids
        d['provenance'].update(source_package=PKG, unresolved_nodes=len(s.unresolved), inferred_vectorgroup=[n for n, _ in s.assumed],
                               pairs_status=dict(sts), notes=['INFERRED: element depends on a VectorGroup string read off the component type name; not a producer-supplied value'])
        p = os.path.join(OUT2 if secondary_only else OUT, s.short + '_mms.json'); json.dump([d], open(p, 'w'), indent=1)
        e_ = check(p)
        rec.update(json_elements=e_[1], json_relations=e_[2], json_errors=len(e_[4]),
                   json_sources=sum(1 for m in d['models'] for e in m['elements'] if e['classification']['uncertainty_category'] == 'parametric'))
        # placement counts
        kinds, placed, placed_inf = collections.Counter(), collections.Counter(), 0
        for f in F.frel:
            k = 'component' if f['owner'] else ('record_field' if f['target'].split('.')[0] in s.records else 'system_value')
            kinds[k] += 1
            if len([x for x in F.uroots_of(f['target']) if x in s.top]) >= 2:
                placed[k] += 1; placed_inf += f['target'] in s.inferred
        pl.append(dict(system=s.name, folder=s.short, uncertain_derived=sum(kinds.values()), placed=sum(placed.values()), placed_inferred=placed_inf,
                       placed_component=placed['component'], placed_system_value=placed['system_value'], placed_record_field=placed['record_field']))
        # attribution + soundness per modelled/INFERRED reconvergent element
        done = set()
        NAIVE = naive_intervals(F)
        for (el, ro), n in sorted(theirs.items()):
            stt = next(x['status'] for x in tr if x['folder'] == s.short and x['element'] == el and x['root'] == ro)
            secr = next(x['secondary_reading'] for x in tr if x['folder'] == s.short and x['element'] == el and x['root'] == ro)
            if not (stt == 'modelled' or secr == 'INFERRED') or el in done: continue
            done.add(el)
            rs = F.uroots_of(el)
            rec_roots = {r2 for (e2, r2) in theirs if e2 == el}
            tf = ti = 0.0
            for r2 in rs:
                terms = F.upath_terms(r2, el); cs = [t for _, t in terms]
                net, sab, hw = sum(cs), sum(abs(t) for t in cs), F.hw(r2)
                cls = classify(cs)
                at.append(dict(system=s.name, folder=s.short, element=el, element_id=sym(el), root=r2, root_id=sym(r2), tier=s.iv[r2]['tier'],
                               root_value_source=s.vsrc.get(r2, ''), root_halfwidth=hw, n_paths=len(cs), is_reconvergent_root=r2 in rec_roots,
                               first_order_net_coeff=net, sum_abs_path_coeff=sab, cls=cls, status=stt, secondary_reading=secr, in_strict_set=(stt == 'modelled'),
                               expected_first_order_contribution=0.0 if cls == 'exact_cancellation' else abs(net) * hw,
                               independent_occurrence_contribution=sab * hw,
                               paths='|'.join('>'.join(sym(x) for x in tr_) for tr_, _ in terms)))
                tf += abs(net) * hw; ti += sab * hw
            b = inner_outer(F, el, rs)
            so.append(dict(system=s.name, folder=s.short, element=el, element_id=sym(el), status=stt, secondary_reading=secr, in_strict_set=(stt == 'modelled'),
                           depends_on_consumer_evaluated=dep_ce(s, el),
                           value_source=s.vsrc.get(el, ''), n_roots=len(rs), roots=';'.join(sym(x) for x in rs),
                           nominal_lo=b['nominal_lo'], nominal_hi=b['nominal_hi'], inner_lower=b['inner_lower'], inner_upper=b['inner_upper'],
                           inner_halfwidth=b['inner_hw'], outer_lower=b['outer_lower'], outer_upper=b['outer_upper'], outer_halfwidth=b['outer_hw'],
                           gap_abs=b['outer_hw'] - b['inner_hw'], first_order_halfwidth=tf, independent_occurrence_halfwidth=ti,
                           first_order_undercovers_inner=tf < b['inner_hw'] * (1 - 1e-9),
                           inner_zero=b['inner_hw'] <= 1e-12 * max(abs(b['nominal_hi']), 1e-300),
                           outer_converged=b['outer_converged'], outer_domain_problem=b['outer_domain_problem'], outer_boxes=b['outer_boxes'],
                           inner_within_outer=(b['outer_lower'] <= b['inner_lower']) and (b['outer_upper'] >= b['inner_upper']),
                           points_evaluated=b['n_points'], points_certified=b['n_certified'],
                           **naive_cols(NAIVE.get(el), b)))
        P.append(rec)
        print(f"{s.short:34s} converted: elements {e_[1]} relations {e_[2]} errors {len(e_[4])} pairs {dict(sts)} ({time.time()-t0:.0f}s)", flush=True)
    for name, rows in (('rq3_tracing.csv', tr), ('rq3_attribution.csv', at), ('rq3_soundness.csv', so), ('placement_counts_v021.csv', pl)):
        if rows:
            with open(os.path.join(SPEC, name), 'w', newline='', encoding='utf-8') as f:
                w = csv.DictWriter(f, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
            print(name, len(rows), flush=True)
    json.dump(P, open(os.path.join(HERE, 'out_v021_counts.json'), 'w'), indent=1, default=str)
    print('DONE', flush=True)


if __name__ == '__main__':
    main()
