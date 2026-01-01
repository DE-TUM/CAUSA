"""Read-only: operator census of the nonlinear LibraryCorpus quantities (mqa/v018/quantities.json),
joined with sampling (run_full_C_sampling.csv), the 25 confirmed revisions (revised_tasks.json,
run_full_revisions.csv) and mq_attr.csv statuses."""
import csv, json, os
from collections import Counter, defaultdict
import sympy as sp

V = r'<HOME>/AppData/Local/Temp/claude/ANON-WORK-MATLAB-source-workspace-MMSCORE/acd8169f-197d-42d7-99b9-1bd898f74985/scratchpad/mqa/v018/'
OUT = os.path.dirname(os.path.abspath(__file__))
Q = json.load(open(V + 'quantities.json', encoding='utf-8'))['quantities']
nl = [q for q in Q if not q['linear']]


def rows(p):
    return list(csv.DictReader(l for l in open(p, encoding='utf-8') if not l.startswith('#')))


samp = {(r['library'], r['system_key'], r['quantity']): r for r in rows(V + 'run_full_C_sampling.csv')}
rev = {(t['library'], t['system_key'], t['quantity']) for t in json.load(open(V + 'revised_tasks.json', encoding='utf-8'))}
revrows = {(r['library'], r['system_key'], r['quantity']): r for r in rows(V + 'run_full_revisions.csv')}


def ops(expr_s, syms):
    e = sp.sympify(expr_s, locals={s: sp.Symbol(s) for s in syms})
    S = set()
    for n in sp.preorder_traversal(e):
        if isinstance(n, sp.Mul):
            fs = [a for a in n.args if a.free_symbols]
            if len(fs) >= 2 and not all(isinstance(a, sp.Pow) and a.exp == -1 for a in fs[1:]) or len([a for a in fs if not (isinstance(a, sp.Pow) and a.exp.is_negative)]) >= 2:
                S.add('product of source terms')
        if isinstance(n, sp.Pow) and n.base.free_symbols:
            x = n.exp
            if x == -1:
                S.add('reciprocal/quotient (^-1)')
            elif x == sp.Rational(1, 2):
                S.add('sqrt')
            elif x == -sp.Rational(1, 2):
                S.add('reciprocal sqrt (^-1/2)')
            elif x.is_Integer and x > 1:
                S.add('integer power (^n, n>=2)')
            elif x.is_Integer and x < -1:
                S.add('negative integer power (^-n, n>=2)')
            else:
                S.add('other power (^%s)' % x)
        if n.free_symbols:
            for cls, name in ((sp.exp, 'exp'), (sp.log, 'log'), (sp.sin, 'sin'), (sp.cos, 'cos'), (sp.tan, 'tan'),
                              (sp.Abs, 'abs'), (sp.Min, 'min'), (sp.Max, 'max'), (sp.atan, 'atan'), (sp.asin, 'asin'),
                              (sp.acos, 'acos'), (sp.sinh, 'sinh'), (sp.cosh, 'cosh'), (sp.tanh, 'tanh'), (sp.sign, 'sign'),
                              (sp.Piecewise, 'piecewise')):
                if isinstance(n, cls):
                    S.add(name)
    return S, e


per = []
C = Counter(); Cconf = Counter(); Cviol = Counter()
for q in nl:
    S, e = ops(q['closed_form'], list(q['symbol_map']))
    key = (q['library'], q['system_key'], q['quantity'])
    sm = samp.get(key, {})
    rr = revrows.get(key, {})
    per.append(dict(library=q['library'], system=q['system_key'], quantity=q['quantity'], n_sources=len(q['sources']),
                    closed_form=q['closed_form'][:200], ops=';'.join(sorted(S)),
                    sampled=bool(sm), outside_enclosure=sm.get('outside_enclosure'), outside_raw=sm.get('outside_raw_remainder'),
                    enc_over_sample=sm.get('enc_hw_over_sample_hw'), revised_confirmed=key in rev,
                    counterfactual=rr.get('counterfactual', '')[:80], verdict=rr.get('verdict', '')))
    for o in S:
        C[o] += 1
        if key in rev:
            Cconf[o] += 1
        if rr:
            Cviol[o] += 1
with open(os.path.join(OUT, 'lib_nl_ops.csv'), 'w', newline='', encoding='utf-8') as f:
    w = csv.DictWriter(f, fieldnames=list(per[0])); w.writeheader(); w.writerows(per)
print('nonlinear quantities', len(nl), 'sampled', sum(p['sampled'] for p in per), 'revised(confirmed set)', sum(p['revised_confirmed'] for p in per),
      'with a revision row', sum(bool(p['verdict']) for p in per))
print('outside enclosure total', sum(int(p['outside_enclosure'] or 0) for p in per), 'outside raw total', sum(int(p['outside_raw'] or 0) for p in per),
      'quantities with outside_raw>0', [(p['system'].split('.')[-1], p['quantity'], p['outside_raw'], p['ops']) for p in per if int(p['outside_raw'] or 0) > 0])
print('per library', Counter(p['library'] for p in per))
print('%-36s %5s %8s %10s' % ('operator', 'nQ', 'violated', 'confirmed'))
for o, n in C.most_common():
    print('%-36s %5d %8d %10d' % (o, n, Cviol[o], Cconf[o]))
print('ops combos', Counter(p['ops'] for p in per).most_common())
print('no op detected:', [(p['quantity'], p['closed_form']) for p in per if not p['ops']][:10])
