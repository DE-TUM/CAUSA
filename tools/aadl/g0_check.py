"""G0 pre-check (semantic fidelity) of the emitted AADL subjects, third pass step 3.

usage: python -I tools/aadl/g0_check.py <folder of tools/aadl/fetch.sh>   -> subjects/aadl/g0_check.csv

Per subject, both variants, four checks:
 G0.1 every source element (an `uncertainty` band and no equation) and every rule (its bound element in the JSON,
      its entry in rules.json and in tasks_all.json) has rows in provenance.csv with the same symbol, the element's
      own provenance entries are among them, and each (file, line) is re-read from the original .aadl text with a
      regular expression (not the parser): the property name is on that association and its value as recorded
      (ms, ms/Byte, Bytes or a count) is found there. In variant B a semantics-derived element is a constant whose
      value must equal provenance.csv `variant_b_value`.
 G0.2 no rule element feeds its own defining relation: the scoped element is not among the transitive inputs of
      its equation, and its bound element is not an input anywhere (rule edges stay out of the physical graph).
      For the functional-budget rules (Lpath_*) this is the "budget does not define itself" check.
 G0.3 every model is one view of MAPPING.md section 2: each element with provenance sits in the model given by the
      package (multi-package subjects) or by the category of the classifier enclosing its first provenance line
      (single-file subjects), recomputed from the .aadl text; elements without provenance (missing values) are
      counted separately.
 G0.4 the alternative declarations of section 8.1 are counted (elements whose quantity is given by more than one
      property in the model), by kind.
"""
import csv
import json
import os
import re
import sys
from collections import Counter, defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import aadl_parse as P  # noqa: E402  (unit tables and the classifier boundaries for G0.3)
import extract  # noqa: E402

ROOT = os.path.abspath(os.path.join(HERE, '..', '..'))
NUM = re.compile(r'(-?\d[\d_]*(?:\.\d[\d_]*)?(?:[eE][+-]?\d+)?)\s*([A-Za-z]+)?')


def path_of(src, f):
    return os.path.join(src, 'osate2', f.split(':', 1)[1]) if f.startswith('osate2:') else os.path.join(src, extract.EX, f)


def assoc_text(path, line):
    lines = open(path, encoding='utf-8', errors='replace').read().split('\n')
    txt, depth = '', 0
    for ln in lines[line - 1:]:
        for ch in ln.split('--')[0]:
            txt += ch
            if ch in '[(':
                depth += 1
            elif ch in '])':
                depth -= 1
            elif ch == ';' and depth == 0:
                return txt
        txt += ' '
    return txt


def numbers(txt, unit):
    vals = []
    for num, u in NUM.findall(txt):
        x = float(num.replace('_', ''))
        u = (u or '').lower()
        if unit in ('ms', 'ms/Byte') and u in P.TIME_MS:
            vals.append(x * P.TIME_MS[u])
        elif unit == 'Bytes' and u in P.SIZE_BYTES:
            vals.append(x * P.SIZE_BYTES[u])
        elif unit == '' and u in ('', 'applies'):
            vals.append(x)
    return vals


def close(a, b):
    return abs(a - b) <= 1e-9 * max(1.0, abs(b))


def reread(src, row):
    """None if the row checks out, else the reason"""
    if row['property'] == 'MISSING':
        return None if row['file'] == '' else 'MISSING row with a file'
    txt = assoc_text(path_of(src, row['file']), int(row['line']))
    key = row['property'].split(' ')[0].split('.')[0].replace('SEI::', '').lower()
    if key == 'actual_connection_binding':
        return None if 'actual_connection_binding' in txt.lower() else 'binding not on line'
    if key == 'end':
        return None if 'end to end flow' in txt.lower() else 'flow not on line'
    if key not in txt.lower():
        return f'{key} not on line'
    if '.' in row['property']:
        m = re.search(row['property'].split('.')[1].split(' ')[0].lower() + r'\s*=>\s*([^;]*);', txt, re.I)
        if not m:
            return 'record field not found'
        txt = m.group(1)
    if not row['value']:
        return None
    lo, hi = [float(x) for x in row['value'].split('..')]
    vals = numbers(txt, row['unit'])
    if not (any(close(v, lo) for v in vals) and any(close(v, hi) for v in vals)):
        return f'value {row["value"]} not found in {txt.strip()[:80]!r}'
    return None


def classifier_map(src, files):
    """file -> sorted [(start line, package, category)]: the classifier enclosing a line is the last one starting
    at or before it (classifiers do not nest in AADL)"""
    out = {}
    for f in files:
        rows = []
        for p in P.parse_file(path_of(src, f), f):
            for c in p['classifiers']:
                rows.append((c['line'], p['name'], c['category']))
            rows.append((p['line'], p['name'], None))
        out[f] = sorted(rows)
    return out


def expected_view(cfg, cmap, f, line):
    rows = [r for r in cmap.get(f, []) if r[0] <= line]
    if not rows:
        return None
    _, pkg, cat = rows[-1]
    if cfg['views'] == 'package':
        return cfg['package_views'].get(pkg.lower())
    return extract.CONCERN.get(cat, 'integration') if cat else 'integration'


def check_subject(src, subj):
    cfg = extract.SUBJECTS[subj]
    d = os.path.join(ROOT, 'subjects', 'aadl', subj)
    prov = list(csv.DictReader(open(os.path.join(d, 'provenance.csv'), encoding='utf-8')))
    by_sym = defaultdict(list)
    for r in prov:
        by_sym[(r['scenario'], r['symbol'])].append(r)
    rules = json.load(open(os.path.join(d, 'rules.json')))
    tasks = json.load(open(os.path.join(d, 'tasks_all.json')))
    cmap = classifier_map(src, cfg['files'])
    fail = Counter()
    notes = []
    n = Counter()
    reread_cache = {}
    for v, fn in (('A', f'{subj}_mms.json'), ('B', f'{subj}_mms_B.json')):
        for s in json.load(open(os.path.join(d, fn))):
            sid_a = s['scenario_id'][:-2] if v == 'B' else s['scenario_id']
            el = {e['id']: (m['id'], e) for m in s['models'] for e in m['elements']}
            preds = defaultdict(set)
            bound_of = {}
            inputs = set()
            for r in s['consistency_relations']:
                if r['operator'] == 'affine':
                    preds[r['to_element_id']].add(r['from_element_id'])
                    inputs.add(r['from_element_id'])
                else:
                    bound_of[r['from_element_id']] = r['to_element_id']
            # G0.1 sources and rules against provenance and the .aadl line
            for eid, (view, e) in el.items():
                is_src = 'uncertainty' in e and eid not in preds
                is_bound = eid in bound_of.values()
                derived = e['classification']['uncertainty_category'] == 'semantics_derived' or \
                    'variant_B' in e.get('osate', {}).get('flags', {})
                if not (is_src or is_bound or (v == 'B' and derived)):
                    continue
                rows = by_sym.get((sid_a, e['symbol']), [])
                n['G0.1 elements'] += 1
                if not rows:
                    fail['G0.1'] += 1
                    notes.append(f'{s["scenario_id"]} {e["symbol"]}: no provenance row')
                    continue
                for p in e.get('provenance', []):
                    if not any(r['file'] == p['file'] and str(r['line']) == str(p['line']) for r in rows):
                        fail['G0.1'] += 1
                        notes.append(f'{s["scenario_id"]} {e["symbol"]}: provenance {p["file"]}:{p["line"]} not in csv')
                for r in rows:
                    k = (r['file'], r['line'], r['property'], r['value'], r['unit'])
                    if k not in reread_cache:
                        reread_cache[k] = reread(src, r)
                    if reread_cache[k]:
                        fail['G0.1'] += 1
                        notes.append(f'{s["scenario_id"]} {e["symbol"]}: {reread_cache[k]}')
                if v == 'B' and 'variant_B' in e.get('osate', {}).get('flags', {}):
                    vb = [r['variant_b_value'] for r in rows if r['variant_b_value']]
                    if not vb or not close(e['fixed_value'], float(vb[0])):
                        fail['G0.1'] += 1
                        notes.append(f'{s["scenario_id"]} {e["symbol"]}: variant B value differs from provenance.csv')
                if is_src and v == 'A':
                    n['G0.1 sources (A)'] += 1
            for rr in [r for r in rules if r['scenario'] == s['scenario_id'] and r.get('rules')]:
                bid = bound_of.get('e_' + rr['element'])
                n['G0.1 rules'] += len(rr['rules'])
                if bid is None or not close(el[bid][1]['fixed_value'], rr['req_hi']):
                    fail['G0.1'] += 1
                    notes.append(f'{s["scenario_id"]} {rr["element"]}: bound element missing or differs')
                why = reread(src, dict(property='Latency', file=rr['req_file'], line=rr['req_line'],
                                       value=f'{rr["req_lo"]}..{rr["req_hi"]}', unit='ms'))
                if why:
                    fail['G0.1'] += 1
                    notes.append(f'{s["scenario_id"]} {rr["element"]}: requirement line: {why}')
                for r in rr['rules']:
                    rid = r['id']
                    t = [t for t in tasks if t['id'].endswith(rid) and t['sid'] == s['scenario_id']]
                    val = r.get('limit', r.get('eps'))
                    if len(t) != 1 or not close(t[0].get('limit', t[0].get('eps')), val) or t[0]['element'] != rr['element']:
                        fail['G0.1'] += 1
                        notes.append(f'{rid}: task missing or differs')
            # G0.2 no rule element in its own definition; bound elements outside the physical graph
            for tgt, b in bound_of.items():
                n['G0.2 rule elements'] += 1
                seen, stack = set(), list(preds.get(tgt, ()))
                while stack:
                    x = stack.pop()
                    if x in seen:
                        continue
                    seen.add(x)
                    stack += list(preds.get(x, ()))
                if tgt in seen or b in inputs or b in preds:
                    fail['G0.2'] += 1
                    notes.append(f'{s["scenario_id"]} {el[tgt][1]["symbol"]}: feeds its own definition or bound is an input')
            # G0.3 model = view
            for eid, (view, e) in el.items():
                pv = e.get('provenance', [])
                if not pv:
                    n['G0.3 no provenance (missing value)'] += 1
                    continue
                exp = expected_view(cfg, cmap, pv[0]['file'], int(pv[0]['line'])) if not pv[0]['file'].startswith('osate2') else None
                n['G0.3 elements'] += 1
                if exp != view:
                    fail['G0.3'] += 1
                    notes.append(f'{s["scenario_id"]} {e["symbol"]}: in model {view}, provenance line gives view {exp}')
    return n, fail, notes


def alternatives():
    """G0.4: elements determined by more than one property (REPORT.md 8.1), distinct across roots"""
    kinds = defaultdict(set)
    for subj in extract.SUBJECTS:
        f = os.path.join(ROOT, 'subjects', 'aadl', subj, 'second_determinations.csv')
        if not os.path.isfile(f):
            continue
        per = defaultdict(dict)
        locs = defaultdict(set)
        for r in csv.DictReader(open(f, encoding='utf-8')):
            k = (r['scenario'], r['element'], r['instance'], r['flow_spec'])
            per[k][r['property']] = r['role']
            locs[k].add(f"{r['file']}:{r['line']}")
        for k4, props in per.items():
            elem = k4[1]
            # distinct across roots: the same element read from the same lines counts once
            key = (subj, elem, tuple(sorted(locs[k4])))
            if any(r.startswith('authored rule') for r in props.values()):
                continue                                   # functional budgets: rules since follow-up step 1
            if 'Latency (flow spec)' in props and 'Compute_Execution_Time' in props:
                kinds['flow-spec Latency next to Compute_Execution_Time'].add(key)
            if 'Deadline' in props and 'Compute_Execution_Time' in props:
                kinds['Deadline (max) next to Compute_Execution_Time.max'].add(key)
            if 'Latency (bus/protocol)' in props:
                kinds['bus Latency next to Transmission_Time'].add(key)
            if 'Latency (flow spec, expanded)' in props:
                kinds['budget on an expanded non-functional flow spec'].add(key)
    allel = set().union(*kinds.values()) if kinds else set()
    return len(allel), {k: len(v) for k, v in kinds.items()}, sorted(allel)


def main(src):
    rows = []
    for subj in extract.SUBJECTS:
        d = os.path.join(ROOT, 'subjects', 'aadl', subj)
        if not os.path.isfile(os.path.join(d, f'{subj}_mms.json')) or not json.load(open(os.path.join(d, f'{subj}_mms.json'))):
            rows.append(dict(subject=subj, result='no scenario (excluded)', checked='', failures='', notes=''))
            continue
        n, fail, notes = check_subject(src, subj)
        rows.append(dict(subject=subj, result='PASS' if not fail else 'FAIL', checked='; '.join(f'{k} {v}' for k, v in n.items()),
                         failures='; '.join(f'{k} {v}' for k, v in fail.items()), notes=' | '.join(notes[:10])))
    total, kinds, items = alternatives()
    with open(os.path.join(ROOT, 'subjects', 'aadl', 'g0_check.csv'), 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=['subject', 'result', 'checked', 'failures', 'notes'], lineterminator='\n')
        w.writeheader()
        for r in rows:
            w.writerow(r)
        w.writerow(dict(subject='G0.4 alternative declarations', result=str(total),
                        checked='; '.join(f'{k}: {v}' for k, v in kinds.items()), failures='',
                        notes='; '.join(f'{s}:{e}@{l[0]}' for s, e, l in items)))
    for r in rows:
        print(r['subject'], r['result'], r['checked'], r['failures'], r['notes'][:300])
    print('G0.4 n =', total, kinds)


if __name__ == '__main__':
    main(*sys.argv[1:])
