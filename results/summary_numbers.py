"""Recompute the numbers of results/SUMMARY.md from the records in this package. Reads only; writes nothing.

usage (from the package root):  python results/summary_numbers.py [table2] [library] [table4] [checks] [timing]
With no argument every section is printed. Each line is '<key>: <value>', and SUMMARY.md names the key.
Needs Python 3 only (standard library)."""
import csv
import glob
import io
import json
import os
import re
import statistics as st
import subprocess
import sys
from collections import Counter, defaultdict
from fractions import Fraction as Fr

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
sys.path.insert(0, os.path.join(ROOT, 'eval', 'common'))
import causa_root  # noqa: E402  (maps the scenario paths of the task files to subjects/)

A5 = os.path.join(ROOT, 'results', 'rq4_adjust', 'data', 'a5')
LIB = os.path.join(ROOT, 'results', 'library', 'v018')
AADL = os.path.join(ROOT, 'subjects', 'aadl')


def p(*parts):
    return os.path.join(ROOT, *parts)


def rd(path):
    """CSV rows; '#' lines (provenance stamps) skipped."""
    return list(csv.DictReader(io.StringIO(''.join(l for l in open(path, encoding='utf-8') if not l.startswith('#')))))


def jl(path):
    return [json.loads(l) for l in open(path, encoding='utf-8') if l.startswith('{')]


def lst(x):
    return x if isinstance(x, list) else ([x] if x else [])


def out(key, value):
    print('%s: %s' % (key, value))


def tasks(name):
    d = json.load(open(p('eval', 'common', 'harness', 'tasks_original', name), encoding='utf-8'))
    return d if isinstance(d, list) else [d]


def element_model(task):
    """name of the model that holds the task's element in its scenario file"""
    d = json.load(open(causa_root.subject(task['file']), encoding='utf-8'))
    for sc in (d if isinstance(d, list) else [d]):
        if sc.get('scenario_id', task['sid']) != task['sid']:
            continue
        for m in sc['models']:
            if any(e['symbol'] == task['element'] for e in m['elements']):
                return m.get('id') or m.get('name')


# ----------------------------------------------------------------------------------------------- Table II
def table2():
    r = subprocess.run([sys.executable, '-I', p('subjects', 'aadl', 'gates', 'G2', 'tools', 'table2_onerule.py'), ROOT],
                       capture_output=True, text=True, check=True).stdout
    block = r.split('(subject, symbol, value)')[1]
    for line in block.splitlines():
        m = re.match(r'(.+?)\s+(\d+)\s+(\d+)\s+(\d+)\s+(\d+)\s+(\d+)\s+(\d+)$', line)
        if m and not line.startswith('CoCoME (+'):
            out('table2 ' + m.group(1).strip() + ' models/elements/relations/sources', '/'.join(m.group(i) for i in range(2, 6)))
            if m.group(1).startswith(('corpus', 'AADL')):
                out('table2 ' + m.group(1).strip() + ' scoped/rules', '%s/%s' % (m.group(6), m.group(7)))
    for name, files in (('UncertainTree', ['ut_ov.json']), ('CoCoME', ['cocome_RT.json', 'cocome_RT_arr174.json'])):
        T = [t for f in files for t in tasks(f)]
        out('table2 %s scoped/rules (evaluated rules)' % name, '%d/%d' % (len({t['element'] for t in T}), len(T)))
    c = dict(l.split(': ') for l in open(os.path.join(LIB, 'run_full_A_counts.txt'), encoding='utf-8').read().split('\n') if ': ' in l)
    out('table2 libraries models/elements/relations/sources/scoped/rules',
        '/'.join(c[k] for k in ('models', 'elements', 'physical_relations', 'sources', 'scoped', 'rules')))


# ----------------------------------------------------------------------------------------------- libraries
def lib_macros():
    return dict(re.findall(r'\\newcommand\{\\(\w+)\}\{([^}]*)\}', open(os.path.join(LIB, 'lib_numbers.tex'), encoding='utf-8').read()))


def library():
    M = lib_macros()
    for k, label in (('libSys', 'systems extracted'), ('libRuleSys', 'systems with rules'), ('libRules', 'rules'),
                     ('libViol', 'violated rules'), ('libViolMulti', 'violated rules with several sources'), ('libSrc', 'sources')):
        out('library ' + label, M[k])
    tier = Counter({(r['library'], r['system_key'], r['source']): r['tier'] for r in rd(os.path.join(LIB, 'kmin.csv'))}.values())
    out('library sources from a standard / at the default', '%d / %d' % (tier['standard'], tier['default']))
    G = rd(os.path.join(LIB, 'run_full_adjust.csv'))
    cert = [g for g in G if g['verdict'] == 'realizable' and g['nonlinear_quantities'] == '0']
    conf = [g for g in G if g['verdict'] == 'realizable' and g['nonlinear_quantities'] != '0']
    unre = [g for g in G if g['verdict'] == 'unrealizable']
    out('library groups / certified / confirmed / unrealizable', '%d / %d / %d / %d' % (len(G), len(cert), len(conf), len(unre)))
    out('library rules in unrealizable groups', sum(int(g['violated_quantities']) for g in unre))
    W = [float(r['witness_relative_excess']) for r in rd(os.path.join(LIB, 'lib_q3.csv'))]
    out('library unrealizable groups with a clear margin (witness relative excess > 1e-9)', '%d of %d (others: %s)'
        % (sum(w > 1e-9 for w in W), len(W), ', '.join('%.2g' % w for w in W if w <= 1e-9)))
    q3 = open(os.path.join(LIB, 'lib_q3.out'), encoding='utf-8').read()
    out('library unrealizable groups still unrealizable with every k_min halved', re.search(r'still unrealizable at k_min/2: (\d+)', q3).group(1))
    for r in rd(p('results', 'library', 'sensitivity', 'summary.csv')):
        out('library sensitivity %s violated / unrealizable groups (clear margin)' % r['setting'],
            '%s / %s (%s)' % (r['violated'], r['unrealizable_groups'], r['unrealizable_clear_margin']))


# ----------------------------------------------------------------------------------------------- Table IV
def mms_rows():
    """UncertainTree, CoCoME and modeled systems: per violated rule (A5 batch; CoCoME 1.74 from cocome_arr174)."""
    info, runs = {}, {}
    for f in glob.glob(os.path.join(A5, '*', '*_info.jsonl')) + glob.glob(p('results', 'rq3_score', 'data', 'cocome_arr174', '*_info.jsonl')):
        for x in jl(f):
            info[x['task']] = x
    for f in glob.glob(os.path.join(A5, '*', '*_runs.jsonl')) + glob.glob(p('results', 'rq3_score', 'data', 'cocome_arr174', '*_runs.jsonl')):
        for x in jl(f):
            runs[x['task']] = x
    arm1 = sum((rd(os.path.join(A5, s, 'rq3_arm1.csv')) for s in ('subjects', 'v21', 'ut')), [])
    arm2 = defaultdict(dict)
    for s in ('subjects', 'v21', 'ut'):
        for r in rd(os.path.join(A5, s, 'rq3_arm2.csv')):
            arm2[r['task']][r['strategy']] = r
    gc = {r['task']: r for r in rd(os.path.join(A5, 'greedy_contrib.csv'))}
    attr = defaultdict(list)
    for r in rd(p('figsrc', 'data', 'rq3_attribution.csv')):
        attr[r['task'] if 'task' in r else r['pair']].append(r)
    T = {t['id']: t for f in ('ut_ov.json', 'cocome_RT.json', 'cocome_RT_arr174.json') for t in tasks(f)}
    groups = {'UncertainTree': sorted({r['task'] for r in arm1 if r['task'].startswith('utree/')}),
              'CoCoME': ['cocome/RT', 'cocome/RT-arr174'],
              'modeled systems': sorted({r['task'] for r in arm1 if r['task'].startswith(('v2/', 'v21/'))})}
    res = {}
    for subj, ids in groups.items():
        rows = []
        for t in ids:
            I, R = info[t], runs[t]
            srcs = sorted((s for s in lst(I['sources']) if s['a'] > 0), key=lambda s: -s['a'])
            rem = {x['source']: x['value'] for x in lst(R['removal'])}
            excess = (I['r_e'] if R['kind'] == 'mag' else I['D'][1]) - float(R['bound'])
            if subj == 'modeled systems':
                label = 'R-' + t.rsplit('/R-', 1)[1]
                ar = attr.get(label) or attr.get(label[2:])
                other = None if not ar else max(ar, key=lambda r: float(r['a_e']))['same_model'] == '0'
            else:
                other = srcs[0]['model'] != element_model(T[t])
            j = arm2[t].get('causa_joint', {})
            if t in gc:
                suffice = int(gc[t]['greedy_contrib_revised'])
            else:
                suffice = R['greedy_contrib']['revised']
            certified = j.get('status') == 'ok'
            confirmed = not certified and R['greedy_contrib'].get('resolved') is True
            n = len(I['R_e'])
            if certified:
                ratio = float(arm2[t]['tighten_all']['cut']) / float(j['cut'])
            elif confirmed:
                ta = arm2[t]['tighten_all']['cut'] if 'tighten_all' in arm2[t] else n * (1 - R['tighten_all']['f_lo'])
                ratio = float(ta) / R['greedy_contrib']['cut']
            else:
                ratio = None
            rows.append(dict(task=t, multi=len(srcs) > 1, other=other, best=rem[srcs[0]['name']] <= min(rem.values()),
                             reach=n, suffice=suffice, certified=certified, confirmed=confirmed, ratio=ratio,
                             gap=float(j['gap']) if certified and j.get('gap') else None))
        res[subj] = rows
    return res


def aadl_rows():
    """AADL variants A and B, jitter (mag_arr) rules, one row per distinct rule (subjects/aadl paper_numbers.py key)."""
    E = rd(os.path.join(AADL, 'expected.csv'))
    aint = {(x['subject'], x['scenario'], x['element'], x['bound']): (x['lo'], x['hi']) for x in E if x['variant'] == 'A'}

    def dkey(x):
        sc = x['scenario'][:-2] if x['variant'] == 'B' and x['scenario'].endswith('_b') else x['scenario']
        return (x['subject'], x['element'], x['kind'], x['bound'], aint[(x['subject'], sc, x['element'], x['bound'])])
    R, I, P = {}, {}, {}
    for f in glob.glob(os.path.join(AADL, 'gates', 'G2', 'records', '*', '*_runs.jsonl')):
        for x in jl(f):
            R[x['task'].split('/', 2)[2]] = x
    for f in glob.glob(os.path.join(AADL, 'gates', 'G2', 'records', '*', '*_info.jsonl')):
        for x in jl(f):
            I[x['task'].split('/', 2)[2]] = x
    for f in glob.glob(os.path.join(AADL, 'gates', 'G2', 'records', '*', '*_plan.json')):
        d = json.load(open(f, encoding='utf-8'))
        for q in (d['tasks'] if isinstance(d, dict) else d):
            P[q['id'].split('/', 2)[2]] = q
    EV = {(x['variant'], x['rule']): x for x in rd(os.path.join(AADL, 'expected_valhi.csv'))}
    res = {}
    for v in 'AB':
        per = defaultdict(list)
        for x in E:
            if x['variant'] == v and x['verdict'] == 'violated':
                per[dkey(x)].append(x)
        rows = []
        for xs in per.values():
            x = sorted(xs, key=lambda y: y['rule'])[0]
            r, inf, cj, pj = R[x['rule']], I.get(x['rule'], {}), R[x['rule']]['causa_joint'], P[x['rule']]['causa_joint']
            srcs = sorted((s for s in lst(inf.get('sources')) if s.get('a', 0) > 0), key=lambda s: -s['a'])
            rem = {q['source']: q['value'] for q in lst(r['removal'])}
            exc, acc, k = r['baseline'] - r['bound'], 0.0, None
            for i, s in enumerate(srcs):
                acc += s['a']
                if acc >= exc - 1e-9 * max(1, abs(exc)):
                    k = i + 1
                    break
            certified = bool(cj['status'] == 'ok' and cj.get('resolved') and cj.get('readback_equal'))
            ratio = None
            if certified:
                n = len(lst(P[x['rule']]['R_e']))
                if r['kind'] == 'mag':
                    fr = r['bound'] / r['baseline']
                else:
                    cn = float(EV[(x['variant'], x['rule'])]['nominal_C'])
                    fr = (r['bound'] - cn) / (inf['D'][1] - cn)
                ratio = n * (1 - fr) / cj['cut']
            rows.append(dict(kind=x['kind'], multi=len(srcs) > 1, other=bool(srcs) and srcs[0]['model'] != x['scoped_view'],
                             best=len(srcs) > 1 and rem[srcs[0]['name']] <= min(rem.values()) + 1e-12 * max(1, abs(min(rem.values()))),
                             reach=len(srcs), suffice=k, certified=certified, confirmed=False,
                             unrealizable=cj['status'] == 'unrealizable', ratio=ratio, gap=pj.get('gap') if certified else None))
        res['AADL ' + v] = rows
    return res


def lib_rows():
    """libraries: violated rules (run_full_score.csv); contributions as run_full.py (mq_attr.csv, run 'full')."""
    F = lambda v: Fr(float(v))  # noqa: E731  exact binary value, as run_full.py
    Q = json.load(open(os.path.join(LIB, 'quantities.json'), encoding='utf-8'))['quantities']
    T = json.load(open(os.path.join(LIB, 'tasks.json'), encoding='utf-8'))
    att = {(int(r['id']), r['run']): r for r in rd(os.path.join(LIB, 'mq_attr.csv'))}
    score = {(r['library'], r['system_key'], r['quantity']): r for r in rd(os.path.join(LIB, 'run_full_score.csv'))}
    aud = {(r['library'], r['system_key'], r['quantity']): r for r in rd(os.path.join(LIB, 'run_full_requirements_audit.csv'))}
    jobs = {j['tag']: j for j in json.load(open(os.path.join(LIB, 'jobs.json'), encoding='utf-8'))}
    jres = {int(r['job']): r for r in rd(os.path.join(LIB, 'mq_jobs.csv'))}
    rows = []
    for t, x in zip(T, Q):
        k = (x['library'], x['system_key'], x['quantity'])
        s = score.get(k)
        if not s or s['status'] != 'violated':
            continue
        r = att[(t['id'], 'full')]
        a = [abs(F(v)) for v in r['coef'].split(';')]
        lam = (F(r['rem_hi']) - F(r['rem_lo'])) / 2
        reach = aud[k]['reach'].split(';')
        eps, rr = F(s['bound']), sum(a) + lam
        order = sorted(range(len(a)), key=lambda j: -a[j])
        if x['linear']:
            acc, kk = Fr(0), None
            for i, j in enumerate(order):
                acc += a[j]
                if rr - acc <= eps:
                    kk = i + 1
                    break
        elif len(a) == 1:
            kk = 1
        else:
            r1 = F(jres[int(jobs['D|%d|%d' % (t['id'], order[0])]['job'])]['r'])
            kk = 1 if r1 <= eps else None        # more than one source: no multi-source removal is recorded
        amax = max(a)
        rows.append(dict(multi=len(a) > 1, other=all(reach[j] == 'other' for j in range(len(a)) if a[j] == amax),
                         reach=sum(v > 0 for v in a), suffice=kk, linear=x['linear']))
    return rows


def table4():
    res = mms_rows()
    res.update(aadl_rows())
    for subj in ('UncertainTree', 'CoCoME', 'AADL B', 'AADL A', 'modeled systems'):
        rows = res[subj]
        jit = [r for r in rows if r.get('kind', 'mag_arr') == 'mag_arr']        # AADL: jitter rules only
        multi = [r for r in jit if r['multi']]
        cov = [r['suffice'] for r in multi if r['suffice'] is not None]
        # over the multi-source rules with a certified revision; where none is certified (CoCoME), the confirmed ones
        ratios = ([r['ratio'] for r in multi if r['certified'] and r['ratio'] is not None]
                  or [r['ratio'] for r in multi if r['confirmed'] and r['ratio'] is not None])
        out('table4 %s violated (several sources)' % subj, '%d (%d)' % (len(jit), len(multi)))
        out('table4 %s largest contribution in another model / best removal' % subj,
            '%d / %d' % (sum(bool(r['other']) for r in multi), sum(bool(r['best']) for r in multi)))
        out('table4 %s sources median reach / suffice' % subj, '%s / %s' % (st.median(r['reach'] for r in multi), st.median(cov)))
        out('table4 %s certified / confirmed / unrealizable' % subj, '%d / %d / %d' % (
            sum(r['certified'] for r in jit), sum(r['confirmed'] for r in jit), sum(r.get('unrealizable', False) for r in jit)))
        out('table4 %s tighten-all median ratio' % subj, '%.3f' % st.median(ratios))
        if subj.startswith('AADL'):
            allr = [r['ratio'] for r in rows if r['ratio'] is not None]
            out('table4 %s tighten-all median ratio, jitter and value-bound revisions (%d)' % (subj, len(allr)), '%.3f' % st.median(allr))
    L = lib_rows()
    M = lib_macros()
    multi = [r for r in L if r['multi']]
    G = rd(os.path.join(LIB, 'run_full_adjust.csv'))
    E6 = [r for r in rd(os.path.join(LIB, 'run_full_E_strategies6.csv')) if r['causa_applicable'] == 'True' and r['tight_applicable'] == 'True']
    out('table4 libraries violated (several sources)', '%d (%d)' % (len(L), len(multi)))
    out('table4 libraries largest contribution in another model / best removal', '%d / %s' % (sum(r['other'] for r in multi), M['libBest']))
    out('table4 libraries sources median reach / suffice', '%s / %s (suffice recorded for %d of %d; the other %d are nonlinear rules with only single removals recorded, none of which covers the excess)'
        % (st.median(r['reach'] for r in multi), st.median(r['suffice'] for r in multi if r['suffice']),
           sum(1 for r in multi if r['suffice']), len(multi), sum(1 for r in multi if not r['suffice'])))
    out('table4 libraries certified / confirmed / unrealizable (groups)', '%d / %d / %d' % (
        sum(g['verdict'] == 'realizable' and g['nonlinear_quantities'] == '0' for g in G),
        sum(g['verdict'] == 'realizable' and g['nonlinear_quantities'] != '0' for g in G), sum(g['verdict'] == 'unrealizable' for g in G)))
    out('table4 libraries tighten-all median ratio (per group)', '%.3f' % st.median(float(r['tight_tightening']) / float(r['causa_tightening']) for r in E6))


# ----------------------------------------------------------------------------------------------- checks
def checks():
    res = mms_rows()
    res.update(aadl_rows())
    gaps = {s: [r['gap'] for r in rows if r['gap'] is not None] for s, rows in res.items()}
    G = rd(os.path.join(LIB, 'run_full_adjust.csv'))
    gaps['libraries'] = [float(g['gamma']) for g in G if g['verdict'] == 'realizable' and g['nonlinear_quantities'] == '0']
    retry = [(r['task'], r['gap']) for r in res['modeled systems'] if r['gap'] and r['gap'] > 1e-9]
    for s, g in gaps.items():
        if g:
            out('checks largest certified affine gap, %s' % s, '%.8g' % max(x for x in g if x <= 1e-9))
    out('checks certified gap above 1e-9 (solver retry margin)', '; '.join('%s %.8g' % rt for rt in retry))
    O = rd(p('results', 'rq2_unfold', 'data', 'phase2', 'oracle_compare.csv'))
    eq = [r for r in O if r['class'].endswith(':equal')]
    out('checks oracle elements equal / max relative difference', '%d / %.3g' % (len(eq), max(float(r['max_rel']) for r in eq)))
    G1 = rd(os.path.join(AADL, 'gates', 'G1.csv'))
    out('checks AADL rules agreeing with the oracle / max relative difference', '%d of %d / %.3g' % (
        sum(r['causa_verdict_agrees'] == '1' for r in G1), len(G1), max(float(r['max_rel_diff']) for r in G1)))
    pn = {r['quantity']: r for r in rd(os.path.join(AADL, 'paper_numbers.csv'))}
    out('checks AADL injected defects detected of injected, variant A; variant B', '%s; %s' % (
        pn['defects detected / defects']['A_rows'], pn['defects detected / defects']['B_rows']))
    rm = open(p('results', 'rq1_audit', 'data', 'audit_pa3run', 'README.md'), encoding='utf-8').read()
    out('checks corpus mutants (results/rq1_audit/data/audit_pa3run/README.md)', re.search(r'Detected .*?rules\.', rm).group(0))


# ----------------------------------------------------------------------------------------------- timing
def timing():
    S = {r['subject']: r for r in rd(p('results', 'cost', 'e2e', 'summary.csv'))}
    out('timing median per library group (s)', S['libraries']['total_median'])
    out('timing median per modeled-system rule (s)', S['corpus']['total_median'])
    out('timing max over all rules and groups (s)', max(float(r['total_max']) for r in S.values()))
    m = [r['eq8_s'] + r['certification_s'] for r in jl(p('results', 'cost', 'e2e', 'mms_python.jsonl')) if 'eq8_s' in r]
    g = [r['eq8_s'] + r['certification_s'] for r in jl(p('results', 'cost', 'e2e', 'lib_python.jsonl'))]
    out('timing max of joint revision program + certification per rule / per group (s)', '%.4f / %.4f' % (max(m), max(g)))


if __name__ == '__main__':
    sections = sys.argv[1:] or ['table2', 'library', 'table4', 'checks', 'timing']
    for s in sections:
        print('== ' + s)
        globals()[s]()
