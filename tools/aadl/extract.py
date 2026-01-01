"""Extract the AADL subjects into the CAUSA scenario schema (subjects/aadl/MAPPING.md).

usage: python -I tools/aadl/extract.py <folder with osate-examples and osate2 (tools/aadl/fetch.sh)> [subject ...]

Per subject, writes subjects/aadl/<subject>/:
  <subject>_mms.json           list of scenarios (one per analysable root system implementation)
  provenance.csv               element, value, file, line, property (one row per property read)
  second_determinations.csv    MAPPING.md 4a
  excluded.csv                 roots and flows not extracted, with the reason
  rules.json                   the authored requirements and the rules derived from them (no verdicts)
No rule is evaluated here (Phase 4: tools/aadl/oracle.py).
"""
import csv
import hashlib
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from instance import Model, Instance, low  # noqa: E402
from latency import Analysis, Excluded  # noqa: E402
from aadl_parse import range_ms  # noqa: E402

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
EX = 'osate-examples'
BASE_TYPES = ('osate2/core/org.osate.contribution.sei/resources/packages/Base_Types.aadl', 'osate2')

# view assignment: 'package' (one view per package) or 'concern' (MAPPING.md section 2 table)
SUBJECTS = {
    'latency_cs': dict(
        title='OSATE latency case study (latency-case-study)',
        files=['latency-case-study/functional.aadl', 'latency-case-study/impl.aadl',
               'latency-case-study/platform.aadl', 'latency-case-study/integration.aadl'],
        views='package',
        package_views={'latency_cs::functional': 'functional', 'latency_cs::impl': 'software',
                       'latency_cs::platform': 'platform', 'latency_cs::integration': 'integration',
                       'base_types': 'software'},
        manual_exclude={}),
    'latency_distributed': dict(
        title='core-examples/flowlatencyexamples/latency-distributed.aadl',
        files=['core-examples/flowlatencyexamples/latency-distributed.aadl'],
        views='concern',
        manual_exclude={'latencytest.partitioned_sei': 'MAPPING.md section 7: partitions declared by '
                        'SEI::Is_Partition / SEI::Partition_Latency (osate2 d1aa7f7 reads partitions only from '
                        'bound virtual processors and would analyse this root like latencytest.generic; '
                        'excluded as committed, see MAPPING.md section 9)'}),
    'samplework': dict(
        title='core-examples/flowlatencyexamples/sampleWork.aadl',
        files=['core-examples/flowlatencyexamples/sampleWork.aadl'],
        views='concern', manual_exclude={}),
    'stabilator': dict(
        title='PSSAFlightControlEGI/AircraftStabilator.aadl',
        files=['PSSAFlightControlEGI/AircraftStabilator.aadl', 'PSSAFlightControlEGI/DataDictionary.aadl'],
        views='concern', manual_exclude={}),
    'speed_regulation': dict(
        title='speed-regulation/model',
        files=['speed-regulation/model/devices.aadl', 'speed-regulation/model/icd.aadl',
               'speed-regulation/model/integration.aadl', 'speed-regulation/model/platform.aadl',
               'speed-regulation/model/software.aadl'],
        views='package',
        package_views={'speed_regulation::devices': 'devices', 'speed_regulation::icd': 'icd',
                       'speed_regulation::integration': 'integration', 'speed_regulation::platform': 'platform',
                       'speed_regulation::software': 'software', 'base_types': 'icd'},
        manual_exclude={}),
    'patterns': dict(
        title='core-examples/patterns (producer-consumer, sense_actuate, voter)',
        files=['core-examples/patterns/producer-consumer.aadl', 'core-examples/patterns/sense_actuate.aadl',
               'core-examples/patterns/voter.aadl'],
        views='concern', manual_exclude={}),
    'display_system': dict(
        title='core-examples/avionics-display/Display_System.aadl',
        files=['core-examples/avionics-display/Display_System.aadl',
               'core-examples/avionics-display/RockwellCollins.aadl'],
        views='concern', manual_exclude={}),
    'esweek_ex3': dict(
        title='esweek2016-tutorial/solutions/exercice3',
        files=['esweek2016-tutorial/solutions/exercice3/devices.aadl',
               'esweek2016-tutorial/solutions/exercice3/software.aadl',
               'esweek2016-tutorial/solutions/exercice3/integration.aadl',
               'esweek2016-tutorial/solutions/exercise2/devices.aadl',
               'esweek2016-tutorial/solutions/exercise2/software.aadl',
               'esweek2016-tutorial/solutions/exercise2/integration.aadl',
               'esweek2016-tutorial/solutions/exercise1/datamodel.aadl',
               'esweek2016-tutorial/solutions/exercise1/software.aadl',
               'esweek2016-tutorial/solutions/exercise1/platform.aadl',
               'esweek2016-tutorial/solutions/exercise1/integration.aadl'],
        root_packages=['emsoft2016::solutions::exercise3::integration'],
        views='package',
        package_views={'emsoft2016::solutions::exercise3::devices': 'devices',
                       'emsoft2016::solutions::exercise3::software': 'software',
                       'emsoft2016::solutions::exercise3::integration': 'integration',
                       'emsoft2016::solutions::exercise2::devices': 'devices',
                       'emsoft2016::solutions::exercise2::software': 'software',
                       'emsoft2016::solutions::exercise2::integration': 'integration',
                       'emsoft2016::solutions::exercise1::datamodel': 'software',
                       'emsoft2016::solutions::exercise1::software': 'software',
                       'emsoft2016::solutions::exercise1::platform': 'platform',
                       'emsoft2016::solutions::exercise1::integration': 'integration', 'base_types': 'software'},
        manual_exclude={}),
}

CONCERN = {'abstract': 'functional', 'thread': 'software', 'thread group': 'software', 'process': 'software',
           'subprogram': 'software', 'subprogram group': 'software', 'data': 'software',
           'processor': 'platform', 'virtual processor': 'platform', 'bus': 'platform', 'virtual bus': 'platform',
           'memory': 'platform', 'device': 'platform', 'system': 'integration', 'feature group': 'software'}
VIEW_NAMES = {'functional': 'Functional view (abstract functions, flow budgets)',
              'software': 'Software view (processes, threads, timing)',
              'platform': 'Execution-platform view (processors, buses, devices, protocols)',
              'integration': 'Integration/deployment view (bindings, end-to-end flows, requirements)',
              'devices': 'Devices view (sensors and actuators package)',
              'icd': 'Interface control view (data types)'}
PREFIX = {'proc': 'Lp', 'sampling': 'Ls', 'queue': 'Lq', 'busqueue': 'Lbq', 'ttfixed': 'TTf', 'ttperbyte': 'TTb',
          'buslat': 'Lb', 'connlat': 'Lc', 'protosampling': 'Lps', 'bussampling': 'Lbs', 'delayed': 'Ld'}


def view_fn(cfg, model):
    def f(assoc, ci):
        if assoc is not None and assoc.get('_pkg'):
            pkg, owner = assoc['_pkg'], assoc.get('_owner')
        elif ci is not None and ci.classifier is not None:
            pkg, owner = ci.classifier['package'], ci.classifier['name']
        else:
            return 'integration'
        if cfg['views'] == 'package':
            return cfg['package_views'][low(pkg)]
        c = model.resolve(owner, pkg) if owner else None
        return CONCERN[c['category']] if c else 'integration'
    return f


def symbol_of(key, used):
    kind, rest = key.split(':', 1)
    base = PREFIX[kind] + '_' + re.sub(r'[^A-Za-z0-9]+', '_', rest).strip('_')
    if len(base) > 56:
        base = base[:48] + '_' + hashlib.sha1(key.encode()).hexdigest()[:6]
    s, n = base, 2
    while s in used and used[s] != key:
        s = f'{base}_{n}'
        n += 1
    used[s] = key
    return s


def fmt(x):
    return float(f'{x:.12g}')


def zonotope(lo, hi):
    return {'type': 'constrained_zonotope', 'center': fmt((lo + hi) / 2), 'G': [fmt((hi - lo) / 2)],
            'A': [], 'b': []}


def extract(subject, src):
    cfg = SUBJECTS[subject]
    files = [(os.path.join(src, EX, f), f) for f in cfg['files']]
    files.append((os.path.join(src, BASE_TYPES[0]), 'osate2:' + BASE_TYPES[0].split('osate2/')[1]))
    m = Model(files)
    out_dir = os.path.join(ROOT, 'subjects', 'aadl', subject)
    os.makedirs(out_dir, exist_ok=True)
    scenarios, scen_b, prov_rows, second_rows, excl_rows, rules = [], [], [], [], [], []
    subj_pkgs = [p for p in m.packages.values() if not p['file'].startswith('osate2')]
    if cfg.get('root_packages'):
        subj_pkgs = [p for p in subj_pkgs if low(p['name']) in cfg['root_packages']]
    roots = [(p['name'], c) for p in subj_pkgs for c in p['classifiers'] if c['impl'] and c['category'] == 'system']
    for pkg, rc in roots:
        rname = rc['name']
        sid = f'aadl_{subject}_{rname.replace(".", "_")}'.lower()
        if low(rname) in cfg['manual_exclude']:
            excl_rows.append(dict(root=rname, etef='*', reason=cfg['manual_exclude'][low(rname)]))
            continue
        I = Instance(m, rname, pkg)
        etefs = I.all_etefs()
        if not etefs:
            continue
        A = Analysis(I, view_fn(cfg, m))
        per = []
        try:
            for ci, e in etefs:
                items, contribs = A.analyse(ci, e)
                per.append((ci, e, items, contribs))
            A.fill_bus_queuing([p[3] for p in per])
            for p in per:
                A.resolve_sampling(p[3])
        except Excluded as ex:
            excl_rows.append(dict(root=rname, etef='*', reason=f'MAPPING.md section 7 (partition): {ex}'))
            continue
        except (NotImplementedError, KeyError) as ex:
            excl_rows.append(dict(root=rname, etef='*', reason=f'outside the parser/semantics subset: {ex}'))
            continue
        scenarios.append(build_scenario(subject, cfg, m, I, A, per, sid, rname, prov_rows, second_rows, rules))
        scen_b.append(build_scenario(subject, cfg, m, I, A, per, sid + '_b', rname, prov_rows, second_rows, rules,
                                     variant='B'))
    with open(os.path.join(out_dir, f'{subject}_mms.json'), 'w', encoding='utf-8', newline='\n') as f:
        json.dump(scenarios, f, indent=1, ensure_ascii=False)
    with open(os.path.join(out_dir, f'{subject}_mms_B.json'), 'w', encoding='utf-8', newline='\n') as f:
        json.dump(scen_b, f, indent=1, ensure_ascii=False)
    write_csv(os.path.join(out_dir, 'provenance.csv'), prov_rows,
              ['scenario', 'element', 'symbol', 'value', 'unit', 'file', 'line', 'property', 'note',
               'revision_meaning', 'variant_b_value'])
    write_csv(os.path.join(out_dir, 'second_determinations.csv'), second_rows,
              ['scenario', 'element', 'instance', 'flow_spec', 'property', 'lo', 'hi', 'file', 'line', 'role'])
    write_csv(os.path.join(out_dir, 'excluded.csv'), excl_rows, ['root', 'etef', 'reason'])
    with open(os.path.join(out_dir, 'rules.json'), 'w', encoding='utf-8', newline='\n') as f:
        json.dump(rules, f, indent=1)
    return scenarios, excl_rows


def write_csv(path, rows, fields):
    with open(path, 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=fields, lineterminator='\n')
        w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k, '') for k in fields})


def revision_meaning(el):
    """what scaling this element's half-width by k (CAUSA keeps the centre) means in the architecture"""
    m, f = el['method'], el['flags']
    P = el['hi']
    if m in ('SAMPLED',):
        return (f'sampling delay band [0, {fmt(P)}] ms of the periodic receiver, scaled about its centre {fmt(P / 2)} ms. '
                f'k=0: fix the dispatch offset (time-triggered phasing): the receiver reads at a fixed, known phase after '
                f'the sender. OSATE has no setting that gives this: under its synchronous-system setting the maximum becomes '
                f'roundUpDiff(cumulative latency, P), in [0, P], only after an earlier sampling point; otherwise it stays P '
                f'(LatencyReportEntry.getActualLatency). 0<k<1: phase jitter k*P. A shorter receiver period P\'=k*P gives '
                f'[0, k*P] instead (same width, centre moved): CAUSA\'s revision is the fixed-offset reading, not a period change.')
    if m.endswith('_SYNC_ROUNDUP'):
        return (f'enclosure [0, {fmt(P)}] of OSATE\'s synchronous round-up; k=0: receiver dispatch aligned with the end of '
                f'the preceding processing (offset scheduling on the shared processor)')
    if m == 'QUEUED' and el['key'].startswith('busqueue:'):
        return ('waiting for the other connections bound to the same asynchronous bus; k=0: no contention (a dedicated '
                'bus or a time-triggered bus schedule), intermediate k: fewer or shorter competing transmissions')
    if m == 'QUEUED':
        return ('queuing delay at the receiving port (Queue_Size x element delay); k<1: smaller queue or faster receiver; '
                'k=0: the receiver consumes each element on arrival')
    if f.get('mixed') and 'DEADLINE' in m:
        return ('processing band between the best case (CET.min, or 0) and the Deadline (assigned, or the default '
                '=> Period); k<1: a tighter deadline / an execution-time bound closer to the best case')
    if f.get('semantics_derived'):
        return 'semantics-derived interval; k scales it about its centre'
    props = ', '.join(sorted({p['property'] for p in el['prov']}))
    return f'tighten the authored range of {props}' if el['kind'] == 'source' else ''


def budget_qualifies(m, vf, assoc):
    """MAPPING section 9 (follow-up step 1): a flow-spec Latency authored in a functional view or on an abstract
    component, on a flow spec that the instance replaces by its flow implementation"""
    c = m.resolve(assoc.get('_owner'), assoc.get('_pkg')) if assoc.get('_owner') else None
    return (c is not None and c['category'] == 'abstract') or vf(assoc, None) == 'functional'


def el_json(k, el, variant):
    sym = el['_sym']
    unit = el.get('unit', 'ms')
    flags = {x: y for x, y in el['flags'].items() if y}
    j = {'id': 'e_' + sym, 'name': el['label'], 'symbol': sym, 'unit': unit}
    derived = bool(flags.get('semantics_derived'))
    if el['kind'] == 'source' and not (variant == 'B' and derived):
        j['uncertainty'] = {'min': fmt(el['lo']), 'max': fmt(el['hi']),
                            'source': ('semantics-derived (OSATE ' + el['method'] + '): ' if derived
                                       else 'authored range: ') + '; '.join(
                                f"{p['property']} @ {p['file']}:{p['line']}" for p in el['prov']),
                            'type': 'interval', 'zonotope': zonotope(el['lo'], el['hi'])}
        cat = 'semantics_derived' if derived else 'parametric'
    elif el['kind'] == 'source':
        j['fixed_value'] = fmt((el['lo'] + el['hi']) / 2)
        cat = 'fixed'
        flags['variant_B'] = (f'semantics-derived interval [{fmt(el["lo"])}, {fmt(el["hi"])}] fixed at its centre '
                              f'(the nominal value CAUSA uses as the zonotope centre)')
    else:
        j['fixed_value'] = fmt(el['lo'])
        cat = 'fixed'
    j['classification'] = {'uncertainty_category': cat, 'source_domain': 'software_timing'}
    j['osate'] = {'method': el['method'], 'instance': el.get('instance', ''), 'key': k, 'flags': flags,
                  'revision_meaning': revision_meaning(el)}
    j['provenance'] = el['prov']
    return j


def interval_of(coef, val):
    lo = sum(a * val[k][0] for k, a in coef.items())
    hi = sum(a * val[k][1] for k, a in coef.items())
    return lo, hi


def build_scenario(subject, cfg, m, I, A, per, sid, rname, prov_rows, second_rows, rules, variant='A'):
    vf = view_fn(cfg, m)
    used_syms = {}
    elements = {}           # key -> (view, element json)
    val = {}                # key -> (lo, hi) as written in this variant
    views = {}
    relations = []
    scoped = []

    def add_el(k):
        if k in elements:
            return
        el = A.E.el[k]
        if '_sym' not in el:
            el['_sym'] = symbol_of(k, A.__dict__.setdefault('_used_syms', {}))
        j = el_json(k, el, variant)
        elements[k] = (el['view'], j)
        views.setdefault(el['view'], [])
        val[k] = ((j['uncertainty']['min'], j['uncertainty']['max']) if 'uncertainty' in j
                  else (j['fixed_value'], j['fixed_value']))
        if variant != 'A':
            return
        derived = bool(el['flags'].get('semantics_derived'))
        common = dict(scenario=sid, element=k, symbol=el['_sym'],
                      revision_meaning=revision_meaning(el) if derived else '',
                      variant_b_value=fmt((el['lo'] + el['hi']) / 2) if derived and el['kind'] == 'source' else '')
        if not el['prov']:
            prov_rows.append(dict(common, value='', unit=el.get('unit', 'ms'), file='', line='', property='MISSING',
                                  note=f'no property gives a value; OSATE contributes {fmt(el["lo"])} ({el["method"]})'))
        for p in el['prov']:
            pv = p.get('value')
            prov_rows.append(dict(common, value=(f"{fmt(pv[0])}..{fmt(pv[1])}" if pv else ''), unit=p.get('unit', ''),
                                  file=p['file'], line=p['line'], property=p['property'], note=p.get('note', '')))

    def equation(tsym, tid, coef, base, desc, prov_text):
        expr = f'{tsym} = ' + ' + '.join(f'{fmt(a)}*{elements[k][1]["symbol"]}' for k, a in sorted(coef.items()))
        for n, (k, a) in enumerate(sorted(coef.items())):
            relations.append({'id': f'R_{base}_{n + 1}', 'from_element_id': elements[k][1]['id'], 'to_element_id': tid,
                              'operator': 'affine', 'expression': expr, 'upr_type': 'parametric',
                              'affine_coeff': fmt(a), 'affine_offset': 0.0, 'description': desc,
                              'provenance': prov_text})

    def add_rules(rule_rec, tsym, base, assoc, rlo, rhi, what):
        bsym = tsym + '_max'
        bj = {'id': 'e_' + bsym, 'name': f'required maximum {what}', 'symbol': bsym, 'unit': 'ms',
              'fixed_value': fmt(rhi), 'classification': {'uncertainty_category': 'fixed', 'source_domain': 'requirement'},
              'osate': {'method': 'REQUIREMENT', 'instance': rule_rec['owner'], 'key': f'req:{base}', 'flags': {}},
              'provenance': [{'file': assoc['file'], 'line': assoc['line'], 'property': rule_rec['req_property'],
                              'note': f'{fmt(rlo)} .. {fmt(rhi)} ms'}]}
        rview = vf(assoc, None)
        views.setdefault(rview, [])
        elements[f'req:{base}'] = (rview, bj)
        relations.append({'id': f'B_{base}', 'from_element_id': 'e_' + tsym, 'to_element_id': bj['id'],
                          'operator': '<=', 'expression': f'{tsym} <= {bsym}', 'upr_type': 'constraint_based',
                          'upr_sigma': f'guard: {tsym} <= {bsym}',
                          'description': f'valhi({fmt(rhi)} ms) from Latency => {fmt(rlo)} .. {fmt(rhi)} ms',
                          'provenance': f"{assoc['file']}:{assoc['line']}"})
        if variant == 'A':
            prov_rows.append(dict(scenario=sid, element=f'req:{base}', symbol=bsym, value=f'{fmt(rlo)}..{fmt(rhi)}',
                                  unit='ms', file=assoc['file'], line=assoc['line'], property=rule_rec['req_property']))
        rule_rec.update(req_lo=fmt(rlo), req_hi=fmt(rhi), req_file=assoc['file'], req_line=assoc['line'],
                        rules=[{'id': f'{sid}/{rule_rec["etef"]}/valhi', 'kind': 'limit_hi', 'limit': fmt(rhi)}] +
                        ([{'id': f'{sid}/{rule_rec["etef"]}/mag', 'kind': 'mag', 'eps': fmt((rhi - rlo) / 2)}]
                         if rhi > rlo else []))
        scoped.extend([tsym, bsym])

    budget_done = {}
    for ci, e, items, contribs in per:
        ename = e['name']
        flow = (ci.pathstr() + '.' if ci.pathstr() else '') + ename
        # budgets of expanded flow specs that qualify (follow-up step 1)
        frames_here = {f for c in contribs for f in c['frames']}
        budgets = {f: A.budgets[f] for f in sorted(frames_here)
                   if f in A.budgets and budget_qualifies(m, vf, A.budgets[f][2])}
        for f in budgets:
            if any(g != f and f[0].startswith(g[0] + '.') for g in budgets):
                raise NotImplementedError(f'nested budgets {f}')
        top = {}
        inner = {f: {} for f in budgets}
        for c in contribs:
            fb = [f for f in c['frames'] if f in budgets]
            for k, a in c['terms']:
                d = inner[fb[0]] if fb else top
                d[k] = d.get(k, 0.0) + a
        order_dep = flow in A.order_dependent_flows
        for f, coef in inner.items():
            path, fname = f
            pbase = 'path_' + re.sub(r'[^A-Za-z0-9]+', '_', path + '_' + fname)
            psym = 'Lpath_' + re.sub(r'[^A-Za-z0-9]+', '_', path + '_' + fname)
            for k in coef:
                add_el(k)
            if f in budget_done:
                assert budget_done[f] == coef, f
            else:
                budget_done[f] = coef
                lo, hi = interval_of(coef, val)
                blo, bhi, assoc, sub = budgets[f]
                pj = {'id': 'e_' + psym, 'name': f'latency of {path} along {fname} (realised by its flow implementation)',
                      'symbol': psym, 'unit': 'ms',
                      'uncertainty': {'min': fmt(lo), 'max': fmt(hi),
                                      'source': 'derived: interval image of the realisation (not authored)',
                                      'type': 'interval', 'zonotope': zonotope(lo, hi)},
                      'classification': {'uncertainty_category': 'derived', 'source_domain': 'software_timing'},
                      'osate': {'method': 'REALISED_FLOW_SPEC', 'instance': path, 'key': f'path:{path}:{fname}',
                                'flags': {}},
                      'provenance': [{'file': assoc['file'], 'line': assoc['line'],
                                      'property': 'flow spec with a flow implementation',
                                      'note': 'budget Latency => %g .. %g ms is a rule on this element' % (blo, bhi)}]}
                pview = vf(assoc, None)
                views.setdefault(pview, [])
                elements[f'path:{path}:{fname}'] = (pview, pj)
                val[f'path:{path}:{fname}'] = (lo, hi)
                equation(psym, pj['id'], coef, pbase, f'realisation of {path}.{fname}: sum of its OSATE contributors',
                         'MAPPING.md section 9 (functional budgets as rules); contributors as for the end-to-end flow')
                rr = dict(scenario=sid, root=rname, etef=f'{path}.{fname}', element=psym, owner=path,
                          rule_type='budget', req_property='Latency (flow spec, functional budget)', variant=variant,
                          enclosure=any(A.E.el[k]['flags'].get('enclosure') for k in coef),
                          order_dependent=any(A.E.el[k]['flags'].get('order_dependent') for k in coef),
                          engine_lo=lo, engine_hi=hi)
                add_rules(rr, psym, pbase, assoc, blo, bhi, f'latency of {path}.{fname} (functional budget)')
                rules.append(rr)
            top[f'path:{path}:{fname}'] = top.get(f'path:{path}:{fname}', 0.0) + 1.0
        for k in top:
            if not k.startswith('path:'):
                add_el(k)
        base = (ci.pathstr().replace('.', '_') + '_' if ci.pathstr() else '') + ename
        tsym = 'L_' + re.sub(r'[^A-Za-z0-9]+', '_', base)
        lo, hi = interval_of(top, val)
        eview = vf(dict(_pkg=e['_pkg'], _owner=e['_owner']), None)
        coef_flat = A.total(contribs)
        enclosure = any(A.E.el[k]['flags'].get('enclosure') for k in coef_flat)
        order_dep = order_dep or any(A.E.el[k]['flags'].get('order_dependent') for k in coef_flat)
        tj = {'id': 'e_' + tsym, 'name': f'end-to-end latency of {flow}', 'symbol': tsym, 'unit': 'ms',
              'uncertainty': {'min': fmt(lo), 'max': fmt(hi),
                              'source': 'derived: interval image of the sources through the affine sum (not authored)',
                              'type': 'interval', 'zonotope': zonotope(lo, hi)},
              'classification': {'uncertainty_category': 'derived', 'source_domain': 'software_timing'},
              'osate': {'method': 'END_TO_END', 'instance': ci.pathstr(), 'key': f'etef:{base}',
                        'flags': {'enclosure': True} if enclosure else {}},
              'provenance': [{'file': decl_file(m, e), 'line': e['line'], 'property': 'end to end flow',
                              'note': ' -> '.join(e['elements'])}]}
        views.setdefault(eview, [])
        elements[f'etef:{base}'] = (eview, tj)
        equation(tsym, tj['id'], top, base, f'OSATE actual latency of {ename}: sum of contributors',
                 'FlowLatencyAnalysisSwitch / LatencyReportEntry.getActualLatency (osate2 d1aa7f7)')
        rule_rec = dict(scenario=sid, root=rname, etef=ename, element=tsym, owner=ci.pathstr(), rule_type='end_to_end',
                        req_property='Latency (end to end flow)', variant=variant, enclosure=enclosure,
                        order_dependent=order_dep)
        req = I.lookup(('etef', ci, ename), 'latency')
        if req:
            v, a, _ = req
            rlo, rhi = range_ms(v)
            add_rules(rule_rec, tsym, base, a, rlo, rhi, f'latency of {ename}')
        else:
            rule_rec.update(rules=[], note='no Latency property on the end-to-end flow: no rule')
        rules.append(rule_rec)
    if variant == 'A':
        budget_keys = {f'path:{p}:{n}' for (p, n) in budget_done}
        for s_ in A.second:
            r = dict(s_, scenario=sid)
            if r['element'] in budget_keys:
                r['role'] = 'authored rule valhi/mag_arr on Lpath (MAPPING section 9, follow-up step 1)'
            second_rows.append(r)
    models = []
    for vid in sorted(views):
        models.append({'id': vid, 'name': VIEW_NAMES.get(vid, vid), 'type': 'AADL ' + vid + ' view',
                       'elements': [j for (v, j) in elements.values() if v == vid]})
    sfx = '' if variant == 'A' else ' (variant B: semantics-derived intervals fixed at their centre)'
    return {'scenario_id': sid, 'name': f'{cfg["title"]}: {rname}{sfx}', 'variant': variant,
            'description': f'Extracted by tools/aadl/extract.py from osate/examples@8db5647 under the OSATE flow '
                           f'latency semantics of osate2@d1aa7f7 (AS-MF-DL-EQ). Mapping: subjects/aadl/MAPPING.md.',
            'nl_description': 'End-to-end latency of each flow = sum of OSATE latency contributors; requirements '
                              'from the flows\' Latency properties (valhi(hi), mag_arr((hi-lo)/2)); functional '
                              'flow budgets as rules on the realised flow-spec latency.',
            'models': models, 'consistency_relations': relations,
            'provenance': {'author': 'osate/examples (SEI), extracted by tools/aadl', 'source': 'osate/examples@8db5647c7d9d',
                           'semantics': 'osate/osate2@d1aa7f7fbca3', 'root': rname, 'scoped_parts': scoped,
                           'variant': variant}}


def decl_file(m, e):
    c = m.resolve(e['_owner'], e['_pkg'])
    return c['file'] if c else ''


def main(src, *subjects):
    for s in subjects or list(SUBJECTS):
        sc, ex = extract(s, src)
        print(f'{s}: {len(sc)} scenarios, {len(ex)} excluded roots;',
              ', '.join(f"{x['scenario_id']}({sum(len(md['elements']) for md in x['models'])} el)" for x in sc))


if __name__ == '__main__':
    main(*sys.argv[1:])
