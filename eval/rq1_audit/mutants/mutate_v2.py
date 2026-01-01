"""Pre-registered mutation generator (audit/PREREGISTRATION_MUTATION.md, with A1, A2).

Reads  audit/inputs/v2_<reading>/<domain>.json  and the baseline
       audit/out/v2_<reading>.csv.
Writes audit/mutants/v2_<reading>/<op>/<domain>__<site>.json (fixture schema plus
       a 'mutation' block and the full 'expected' outcome), and
       audit/mutants/index.csv (one row per mutant).

Deterministic and exhaustive: every operator at every site where it applies.
The expectation of each mutant is derived from the operator's row and the
baseline, never from a run on the mutant.
"""
import copy, csv, json, math, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
AUDIT = HERE   # CAUSA: the mutant set lives in eval/rq1_audit/mutants/mutants
OUT = os.path.join(AUDIT, 'mutants')
READINGS = ('arr', 'ret')


# ---------------------------------------------------------------- structure
class Arch:
    def __init__(self, a):
        self.a = a
        self.el = {e['name']: e for e in a['elements']}
        self.phys = [r for r in a['relations'] if r['kind'] == 'physical']
        self.redges = [r for r in a['relations'] if r['kind'] == 'rule_edge']
        self.phys_in = {}
        for r in self.phys:
            self.phys_in.setdefault(r['target'], []).append(r)
        self.rule_in = {}
        for r in self.redges:
            self.rule_in.setdefault(r['bound'], []).append(r)
        self.sources = sorted(n for n, e in self.el.items()
                              if n not in self.phys_in and e['band'])

    def anc(self, x):
        seen, st = set(), [x]
        while st:
            y = st.pop()
            for r in self.phys_in.get(y, []):
                for u in r['inputs']:
                    if u not in seen:
                        seen.add(u); st.append(u)
        return seen

    def arr_defined(self, x):
        e = self.el[x]
        return x in self.sources or x in self.phys_in or e['value'] is not None

    def checked(self, e):
        """x(e): follow single rule edges only; returns (x, rule edges followed)."""
        n = 0
        while e in self.rule_in:
            rs = self.rule_in[e]
            if len(rs) != 1:
                raise SystemExit(f'multi-edge bound {e}: not in the pre-registration')
            e = rs[0]['bounded']; n += 1
        return e, n

    def base(self, e):
        x, _ = self.checked(e)
        while True:
            rs = self.phys_in.get(x, [])
            if (len(rs) == 1 and rs[0]['form'] == 'affine' and len(rs[0]['inputs']) == 1
                    and self.arr_defined(rs[0]['inputs'][0])):
                if rs[0]['coeffs'][0] == 0:
                    return x                       # constant: anchors itself
                x = rs[0]['inputs'][0]
                x, _ = self.checked(x)
            else:
                return x

    def reach(self, b):
        an = self.anc(b)
        return [s for s in self.sources if s == b or s in an]

    def lamzero(self, b):
        for y in self.anc(b) | {b}:
            for r in self.phys_in.get(y, []):
                if r['form'] != 'affine':
                    return False
        return True

    def steps_closure(self, e):
        x, nre = self.checked(e)
        tg = self.anc(x) | {x}
        return sum(len(r['id'].split('+')) for r in self.phys if r['target'] in tg) + nre

    def steps_full(self):
        return sum(len(r['id'].split('+')) for r in self.phys) + len(self.redges)


def kind(phi):
    if phi['op'] == 'mag':
        return 'mag'
    if phi['op'] == 'src':
        return 'src'
    if (phi['op'] == 'and' and len(phi['args']) == 2 and phi['args'][0]['op'] == 'mag'
            and phi['args'][1]['op'] == 'nondeg'):
        return 'cmp'
    return 'other'


def eps_of(phi):
    return phi['eps'] if phi['op'] == 'mag' else phi['args'][0]['eps']


BASE = os.path.join(AUDIT, '..', '..', '..', 'results', 'rq1_audit', 'rerun', 'audit_corpus')         # audit-v21: --base DIR (the baseline run's output directory)


def load_baseline(reading):
    import provenance
    rows = {}
    for r in provenance.rows(os.path.join(BASE, f'v2_{reading}.csv')):
        rows[(r['scenario'], r['rule_id'])] = r
    return rows


# ---------------------------------------------------------------- mutants
def expected_outcome(arch, dom, base_rows, mut_rules, op_row):
    """Full expectation: baseline decisions + the operator's row."""
    exp = {}
    for q in arch.a['rules']:
        b = base_rows[(dom, q['id'])]
        exp[q['id']] = {'status': b['status'], 'decision': b['decision']}
    for m in mut_rules:
        exp[m['id']] = {'status': 'defined', 'decision': None}
    for rid, dec in op_row['decisions'].items():
        exp[rid]['decision'] = dec
    if op_row['mus']:
        in_mus = {r for s in op_row['mus'] for r in s}
        for rid in op_row['group_rules']:
            if exp[rid]['status'] == 'defined':
                exp[rid]['decision'] = ('contradiction' if rid in in_mus
                                        else 'in_contradictory_group_not_in_mus')
    missing = [k for k, v in exp.items() if v['decision'] is None]
    if missing:
        raise SystemExit(f'no expectation for {missing}')
    return exp


def build(reading, dom, arch, base_rows, steps_full):
    rules = arch.a['rules']
    defined = {q['id']: base_rows[(dom, q['id'])]['status'] == 'defined' for q in rules}
    ret_rows = load_baseline('ret') if reading == 'arr' else None
    # group of each defined original rule, by base element; cross-check with the baseline
    grp = {}
    for q in rules:
        if defined[q['id']]:
            b = arch.base(q['element'])
            g = base_rows[(dom, q['id'])]['group']
            if g != b:
                raise SystemExit(f'{dom} {q["id"]}: generator base {b} != baseline group {g}')
            grp[q['id']] = b
    members = {}
    for rid, b in grp.items():
        members.setdefault(b, []).append(rid)
    byid = {q['id']: q for q in rules}
    for b, ids in members.items():                     # preconditions of the expectations
        if sum(kind(byid[i]['phi']) == 'cmp' for i in ids) > 1:
            raise SystemExit(f'{dom}: group {b} has >1 compound rule (M1 expectation)')
        if sum(kind(byid[i]['phi']) == 'mag' for i in ids) > 1:
            raise SystemExit(f'{dom}: group {b} has >1 mag rule (M4 expectation)')

    out = []

    def emit(op, cls, site, e, injected, op_row, control=False, target=None):
        b = arch.base(e)
        rid_group = members.get(b, []) + [m['id'] for m in injected]
        op_row['group_rules'] = rid_group
        exp = expected_outcome(arch, dom, base_rows, injected, op_row)
        mut = copy.deepcopy(arch.a)
        mut['id'] = f'mut_v2_{reading}_{op}_{dom}__{site}'
        mut['rules'] = rules + injected
        mut['mutation'] = {
            'op': op, 'class': cls, 'reading': reading, 'domain': dom,
            'site_element': e, 'base': b, 'target_rule': target,
            'injected': [m['id'] for m in injected], 'control': control,
            'steps_closure': None if control else arch.steps_closure(e),
            'steps_full': None if control else steps_full,
        }
        mut['expected'] = {
            'rules': exp,
            'mutant_group': {'base': b, 'mus': sorted(sorted(s) for s in op_row['mus']),
                             'equivalence_classes_with_injected':
                                 sorted(sorted(s) for s in op_row.get('eq', []))},
            'other_groups': 'no MUS and no equivalence class (as at baseline)',
        }
        out.append(mut)

    k = reading
    site_elems = sorted({q['element'] for q in rules})

    # M1
    for q in rules:
        if defined[q['id']] and kind(q['phi']) == 'cmp':
            m = {'id': 'MUT-M1', 'element': q['element'], 'phi': {'op': 'mag', 'k': k, 'eps': 0}}
            emit('M1', 'contradiction', q['id'], q['element'], [m],
                 {'decisions': {q['id']: 'contradiction', 'MUT-M1': 'contradiction'},
                  'mus': [[q['id'], 'MUT-M1']]}, target=q['id'])
    # M2
    for e in site_elems:
        if not any(q['element'] == e and defined[q['id']] and kind(q['phi']) in ('mag', 'cmp')
                   for q in rules):
            continue
        b = arch.base(e); S = arch.reach(b)
        if not S:
            continue
        m1 = {'id': 'MUT-M2-1', 'element': e, 'phi': {'op': 'nondeg', 'k': k}}
        m2 = {'id': 'MUT-M2-2', 'element': e,
              'phi': {'op': 'src', 'eps': [{'source': s, 'eps': 0} for s in S]}}
        if arch.lamzero(b):
            mus = [['MUT-M2-1', 'MUT-M2-2']]
            mus += [[rid, 'MUT-M2-2'] for rid in members.get(b, [])
                    if kind(byid[rid]['phi']) == 'cmp']                       # amendment A1
            emit('M2', 'contradiction', e, e, [m1, m2], {'decisions': {}, 'mus': mus})
        else:                                                            # amendment A3
            grp_ids = members.get(b, [])
            cmps = [i for i in grp_ids if kind(byid[i]['phi']) == 'cmp']
            mags = [i for i in grp_ids if kind(byid[i]['phi']) == 'mag']
            dec = {'MUT-M2-1': 'redundant' if cmps else 'irredundant', 'MUT-M2-2': 'irredundant'}
            for c in cmps:
                if any(eps_of(byid[g]['phi']) <= eps_of(byid[c]['phi']) for g in mags):
                    dec[c] = 'redundant'
            emit('M2', 'contradiction', e, e, [m1, m2], {'decisions': dec, 'mus': []},
                 control=True)
    # M3
    for q in rules:
        if defined[q['id']] and kind(q['phi']) in ('mag', 'cmp') and eps_of(q['phi']) > 0:
            m = {'id': 'MUT-M3', 'element': q['element'],
                 'phi': {'op': 'mag', 'k': k, 'eps': 2 * eps_of(q['phi'])}}
            emit('M3', 'redundancy', q['id'], q['element'], [m],
                 {'decisions': {'MUT-M3': 'redundant'}, 'mus': []}, target=q['id'])
    # M4
    for q in rules:
        if not (defined[q['id']] and kind(q['phi']) == 'mag'):
            continue
        b = arch.base(q['element']); S = arch.reach(b)
        if not S:
            continue
        es = eps_of(q['phi']) / 2 ** math.ceil(math.log2(len(S))) if len(S) > 1 else eps_of(q['phi'])
        m = {'id': 'MUT-M4', 'element': q['element'],
             'phi': {'op': 'src', 'eps': [{'source': s, 'eps': es} for s in S]}}
        if arch.lamzero(b):
            emit('M4', 'redundancy', q['id'], q['element'], [m],
                 {'decisions': {q['id']: 'redundant', 'MUT-M4': 'irredundant'}, 'mus': []},
                 target=q['id'])
        else:
            emit('M4', 'redundancy', q['id'], q['element'], [m],
                 {'decisions': {'MUT-M4': 'irredundant'}, 'mus': []}, control=True, target=q['id'])
    # M5
    for e in site_elems:
        b = arch.base(e); S = set(arch.reach(b))
        un = [s for s in arch.sources if s not in S]
        if not un:
            continue
        m = {'id': 'MUT-M5', 'element': e, 'phi': {'op': 'src', 'eps': [{'source': un[0], 'eps': 0}]}}
        emit('M5', 'vacuous', e, e, [m], {'decisions': {'MUT-M5': 'vacuous'}, 'mus': []})
    # M6
    if reading == 'arr':
        for q in rules:
            if (defined[q['id']] and kind(q['phi']) == 'mag'
                    and ret_rows[(dom, q['id'])]['status'] == 'defined'):
                m = {'id': 'MUT-M6', 'element': q['element'],
                     'phi': {'op': 'mag', 'k': 'ret', 'eps': eps_of(q['phi'])}}
                emit('M6', 'redundancy', q['id'], q['element'], [m],
                     {'decisions': {'MUT-M6': 'redundant'}, 'mus': []}, target=q['id'])
    # M7
    for q in rules:
        if defined[q['id']]:
            m = {'id': 'MUT-M7', 'element': q['element'], 'phi': copy.deepcopy(q['phi'])}
            emit('M7', 'equivalence', q['id'], q['element'], [m],
                 {'decisions': {q['id']: 'redundant', 'MUT-M7': 'redundant'}, 'mus': [],
                  'eq': [[q['id'], 'MUT-M7']]}, target=q['id'])
    return out


def main():
    global BASE
    import argparse, provenance
    ap = argparse.ArgumentParser()
    ap.add_argument('--base', default=BASE, help='directory holding the baseline v2_<reading>.csv')
    BASE = os.path.abspath(ap.parse_args().base)
    rel = lambda p: os.path.relpath(p, provenance.ROOT).replace('\\', '/')
    stamp = provenance.stamp_line(__file__, [rel(os.path.join(BASE, f'v2_{r}.csv')) for r in READINGS]
                                  + [f'audit/inputs/v2_{r}/*.json' for r in READINGS])
    if os.path.isdir(OUT):                 # remove old files only: cloud can lock directories
        for dp, _, fns in os.walk(OUT):
            for fn in fns:
                os.remove(os.path.join(dp, fn))
    index = []
    for reading in READINGS:
        base_rows = load_baseline(reading)
        indir = os.path.join(AUDIT, '..', '..', '..', 'subjects', 'corpus', 'audit_inputs', f'v2_{reading}')
        for fn in sorted(os.listdir(indir)):
            if not fn.endswith('.json'):
                continue
            dom = fn[:-5]
            arch = Arch({k: v for k, v in json.load(open(os.path.join(indir, fn))).items() if k != 'provenance'})
            for mut in build(reading, dom, arch, base_rows, arch.steps_full()):
                mut = {'provenance': stamp, **mut}
                md = mut['mutation']
                d = os.path.join(OUT, f'v2_{reading}', md['op'])
                os.makedirs(d, exist_ok=True)
                site = mut['id'].split('__', 1)[1]
                path = os.path.join(d, f'{dom}__{site}.json')
                with open(path, 'w', newline='\n') as f:
                    json.dump(mut, f, indent=1)
                index.append([os.path.relpath(path, AUDIT).replace('\\', '/'), reading, md['op'],
                              md['class'], dom, md['site_element'], md['base'], md['target_rule'] or '',
                              int(md['control']), md['steps_closure'] if md['steps_closure'] is not None else '',
                              md['steps_full'] if md['steps_full'] is not None else ''])
    with open(os.path.join(OUT, 'index.csv'), 'w', newline='') as f:
        f.write(stamp + '\n')
        w = csv.writer(f, lineterminator='\n')
        w.writerow(['file', 'reading', 'op', 'class', 'domain', 'site_element', 'base',
                    'target_rule', 'control', 'steps_closure', 'steps_full'])
        w.writerows(index)
    print('mutants:', len(index))


if __name__ == '__main__':
    sys.exit(main())
