"""Unit tests for tools/aadl (parser, instance model, latency engine) and the per-subject provenance check.

usage (from the repository root):  AADL_SRC=<folder of tools/aadl/fetch.sh> python -I -m unittest discover -s tools/aadl/tests
The provenance tests re-read every line named in subjects/aadl/<subject>/provenance.csv with a regular
expression that does not use the parser, and check the recorded value. They are skipped if AADL_SRC is unset.
"""
import csv
import json
import os
import re
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import aadl_parse as P  # noqa: E402
from instance import Model, Instance  # noqa: E402
from latency import Analysis  # noqa: E402

ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
SRC = os.environ.get('AADL_SRC')

SNIPPET = """
package demo::functional
public
  with other_pkg;
  abstract sensing
  features
    dataout : out data port;
  flows
    src0 : flow source dataout;
  properties
    latency => 1 ms .. 3 ms applies to src0;
  end sensing;
  abstract actuating
  features
    datain : in data port;
  flows
    snk0 : flow sink datain {Latency => 500 us .. 2 ms;};
  end actuating;
  system top
  end top;
  system implementation top.i
  subcomponents
    s : abstract sensing;
    a : abstract actuating {Compute_Execution_Time => 1 ps .. 2 sec;};
  connections
    c0 : port s.dataout -> a.datain {Timing => immediate;};
  flows
    e2e : end to end flow s.src0 -> c0 -> a.snk0 {Latency => 1 min .. 2 min;};
  properties
    Period => 20 ms applies to s, a;
    Transmission_Time => [ Fixed => 1 ms .. 2 ms; PerByte => 1 us .. 10 us; ] applies to s.dataout;
  end top.i;
  system implementation top.j extends top.i
  subcomponents
    a : refined to abstract actuating {Period => 5 ms;};
  end top.j;
end demo::functional;
"""


class TestParser(unittest.TestCase):
    def setUp(self):
        self.p = P.parse_text(SNIPPET, 'snippet.aadl')[0]
        self.c = {c['name'].lower(): c for c in self.p['classifiers']}

    def test_package_with(self):
        self.assertEqual(self.p['name'], 'demo::functional')
        self.assertEqual(self.p['with'], ['other_pkg'])
        self.assertEqual(set(self.c), {'sensing', 'actuating', 'top', 'top.i', 'top.j'})

    def test_flow_spec_and_applies_to(self):
        s = self.c['sensing']
        self.assertEqual(s['flow_specs'][0]['kind'], 'source')
        a = s['properties'][0]
        self.assertEqual(a['lname'], 'latency')
        self.assertEqual(a['applies_to'], ['src0'])
        self.assertEqual(P.range_ms(a['value']), (1.0, 3.0))
        self.assertEqual(a['line'], 11)

    def test_units(self):
        snk = self.c['actuating']['flow_specs'][0]['properties'][0]
        self.assertEqual(P.range_ms(snk['value']), (0.5, 2.0))
        sub = self.c['top.i']['subcomponents'][1]['properties'][0]
        lo, hi = P.range_ms(sub['value'])
        self.assertAlmostEqual(lo, 1e-9)
        self.assertEqual(hi, 2000.0)
        e = self.c['top.i']['etefs'][0]
        self.assertEqual(P.range_ms(e['properties'][0]['value']), (60000.0, 120000.0))
        self.assertEqual(P.to_bytes(P.Value(k='num', v=2, unit='KByte')), 2000.0)
        self.assertEqual(P.to_bytes(P.Value(k='num', v=16, unit='bits')), 2.0)

    def test_dotted_applies_and_record(self):
        props = self.c['top.i']['properties']
        self.assertEqual(props[0]['applies_to'], ['s', 'a'])
        tt = props[1]
        self.assertEqual(tt['applies_to'], ['s.dataout'])
        self.assertEqual(P.range_ms(tt['value']['fields']['perbyte']), (0.001, 0.01))

    def test_connections_flows_extends(self):
        i = self.c['top.i']
        self.assertEqual(i['connections'][0]['src'], 's.dataout')
        self.assertEqual(i['connections'][0]['dst'], 'a.datain')
        self.assertEqual(i['etefs'][0]['elements'], ['s.src0', 'c0', 'a.snk0'])
        j = self.c['top.j']
        self.assertEqual(j['extends'], 'top.i')
        self.assertTrue(j['subcomponents'][0]['refined'])

    def test_annex_and_comments_skipped(self):
        txt = 'package x\npublic\n -- c\n system s\n annex EMV2 {** use types a; **};\n end s;\nend x;\n'
        self.assertEqual(P.parse_text(txt)[0]['classifiers'][0]['name'], 's')

    def test_unknown_unit_raises(self):
        with self.assertRaises(ValueError):
            P.to_ms(P.Value(k='num', v=1, unit='fortnight'))


def model_of(text):
    d = tempfile.mkdtemp()
    f = os.path.join(d, 'm.aadl')
    with open(f, 'w') as h:
        h.write(text)
    return Model([(f, 'm.aadl')])


class TestInstance(unittest.TestCase):
    def setUp(self):
        self.m = model_of(SNIPPET)

    def test_contained_and_refined(self):
        I = Instance(self.m, 'top.i', 'demo::functional')
        a = I.find(I.root, 'a')
        v, assoc, _ = I.lookup(('comp', a), 'period')
        self.assertEqual(P.to_ms(v), 20.0)
        J = Instance(self.m, 'top.j', 'demo::functional')
        a = J.find(J.root, 'a')
        # the contained association of the enclosing implementation wins over the subcomponent's own
        v, assoc, _ = J.lookup(('comp', a), 'period')
        self.assertEqual(P.to_ms(v), 20.0)
        self.assertEqual(assoc['line'], 30)

    def test_flow_spec_latency_and_deadline_default(self):
        I = Instance(self.m, 'top.i', 'demo::functional')
        s = I.find(I.root, 's')
        v, assoc, _ = I.lookup(('flow', s, 'src0'), 'latency')
        self.assertEqual(P.range_ms(v), (1.0, 3.0))
        dv, da, assigned = I.deadline(s)
        self.assertFalse(assigned)
        self.assertEqual(P.to_ms(dv), 20.0)

    def test_expand(self):
        I = Instance(self.m, 'top.i', 'demo::functional')
        (ci, e), = I.all_etefs()
        items = I.expand_etef(ci, e)
        self.assertEqual([x[0] for x in items], ['spec', 'conn', 'spec'])


ENGINE = """
package eng
public
  thread tsrc
  features o : out data port;
  flows f : flow source o;
  properties Dispatch_Protocol => Periodic; Period => 10 ms; Compute_Execution_Time => 1 ms .. 2 ms;
  end tsrc;
  thread tdst
  features i : in data port; q : in event data port;
  flows f : flow sink i; g : flow sink q;
  properties Dispatch_Protocol => Periodic; Period => 20 ms; Compute_Execution_Time => 3 ms .. 5 ms;
  end tdst;
  thread tsrc2
  features o : out event data port;
  flows f : flow source o;
  properties Compute_Execution_Time => 1 ms .. 1 ms;
  end tsrc2;
  thread tq
  features q : in event data port;
  flows g : flow sink q;
  properties Compute_Execution_Time => 2 ms .. 4 ms; Queue_Size => 3 applies to q;
  end tq;
  process p
  end p;
  process implementation p.i
  subcomponents a : thread tsrc; b : thread tdst; c : thread tsrc2; d : thread tq;
  connections k1 : port a.o -> b.i; k2 : port c.o -> d.q;
  flows e1 : end to end flow a.f -> k1 -> b.f {Latency => 10 ms .. 30 ms;};
        e2 : end to end flow c.f -> k2 -> d.g;
  end p.i;
  system s end s;
  system implementation s.i
  subcomponents pp : process p.i;
  end s.i;
end eng;
"""


class TestEngine(unittest.TestCase):
    def run_engine(self):
        I = Instance(model_of(ENGINE), 's.i', 'eng')
        A = Analysis(I, lambda a, ci: 'v')
        per = {}
        for ci, e in I.all_etefs():
            per[e['name']] = A.analyse(ci, e)[1]
        A.fill_bus_queuing(list(per.values()))
        for c in per.values():
            A.resolve_sampling(c)
        return A, per

    def test_async_sampling(self):
        A, per = self.run_engine()
        coef = A.total(per['e1'])
        # first periodic: 0; a: CET [1,2]; b sampled at period 20 (20 % 10 == 0 -> P = 10); b: CET [3,5]
        self.assertEqual(A.osate_min_max(coef), (4.0, 17.0))
        s = [k for k in coef if k.startswith('sampling:')]
        self.assertEqual(len(s), 1)
        self.assertEqual((A.E.el[s[0]]['lo'], A.E.el[s[0]]['hi']), (0.0, 10.0))
        self.assertTrue(A.E.el[s[0]]['flags']['semantics_derived'])

    def test_queue(self):
        A, per = self.run_engine()
        coef = A.total(per['e2'])
        # c: CET 1..1 (constant); d aperiodic: queue [0, 3 x worst 4] and CET [2,4]
        self.assertEqual(A.osate_min_max(coef), (3.0, 17.0))
        q = [k for k in coef if k.startswith('queue:')][0]
        self.assertTrue(A.E.el[q]['flags']['endpoint_coupled'])
        self.assertEqual(A.E.el['proc:pp.c:f']['kind'], 'const')


class TestLeastRevision(unittest.TestCase):
    """oracle.least_revision against an exhaustive search over the LP's vertices (min sum(1-k) s.t.
    sum c k <= eps, 0 <= k <= 1: a vertex has every k in {0, 1} except at most one)"""

    def test_against_vertices(self):
        import itertools
        import random
        sys.path.insert(0, os.path.dirname(HERE))
        from oracle import least_revision
        rnd = random.Random(7)
        for _ in range(300):
            n = rnd.randint(1, 6)
            c = {f's{i}': (rnd.choice([rnd.uniform(0.1, 10), 1.0, 2.0]), 'v', False) for i in range(n)}
            tot = sum(x for x, _, _ in c.values())
            eps = rnd.uniform(0, tot)
            k, after = least_revision(c, eps)
            obj = sum(1 - x for x in k.values())
            self.assertAlmostEqual(sum(c[s][0] * k.get(s, 1.0) for s in c), min(tot, eps), places=9)
            best = float('inf')
            names = list(c)
            for bits in itertools.product([0.0, 1.0], repeat=n):
                for f in [None] + names:
                    kk = dict(zip(names, bits))
                    if f is not None:
                        rest = eps - sum(c[s][0] * kk[s] for s in names if s != f)
                        kk[f] = rest / c[f][0]
                        if not (-1e-12 <= kk[f] <= 1 + 1e-12):
                            continue
                    if sum(c[s][0] * kk[s] for s in names) <= eps + 1e-9:
                        best = min(best, sum(1 - kk[s] for s in names))
            self.assertAlmostEqual(obj, best, places=9)


class TestSubjects(unittest.TestCase):
    """every recorded value is re-read from its source line (regex, not the parser)"""

    NUM = re.compile(r'(-?\d[\d_]*(?:\.\d[\d_]*)?(?:[eE][+-]?\d+)?)\s*([A-Za-z]+)?')

    def assoc_text(self, path, line, prop):
        with open(path, encoding='utf-8', errors='replace') as f:
            lines = f.read().split('\n')
        txt = ''
        depth = 0
        for ln in lines[line - 1:]:
            ln = ln.split('--')[0]
            for ch in ln:
                txt += ch
                if ch in '[(':
                    depth += 1
                elif ch in '])':
                    depth -= 1
                elif ch == ';' and depth == 0:
                    return txt
            txt += ' '
        return txt

    def numbers(self, txt, unit):
        vals = []
        for num, u in self.NUM.findall(txt):
            x = float(num.replace('_', ''))
            u = (u or '').lower()
            if unit in ('ms', 'ms/Byte') and u in P.TIME_MS:
                vals.append(x * P.TIME_MS[u])
            elif unit == 'Bytes' and u in P.SIZE_BYTES:
                vals.append(x * P.SIZE_BYTES[u])
            elif unit == '' and u in ('', 'applies'):
                vals.append(x)
        return vals

    def test_provenance(self):
        if not SRC:
            self.skipTest('AADL_SRC not set')
        n = 0
        for subj in sorted(os.listdir(os.path.join(ROOT, 'subjects', 'aadl'))):
            f = os.path.join(ROOT, 'subjects', 'aadl', subj, 'provenance.csv')
            if not os.path.isfile(f):
                continue
            for r in list(csv.DictReader(open(f, encoding='utf-8'))):
                if r['property'] == 'MISSING':
                    self.assertEqual(r['file'], '')
                    continue
                path = (os.path.join(SRC, 'osate2', r['file'].split(':', 1)[1]) if r['file'].startswith('osate2:')
                        else os.path.join(SRC, 'osate-examples', r['file']))
                txt = self.assoc_text(path, int(r['line']), r['property'])
                key = r['property'].split(' ')[0].split('.')[0].replace('SEI::', '').lower()
                if key == 'actual_connection_binding':
                    self.assertIn('actual_connection_binding', txt.lower(), (subj, r))
                    continue
                if key == 'end':
                    self.assertIn('end to end flow', txt.lower(), (subj, r))
                    continue
                self.assertIn(key, txt.lower(), (subj, r, txt))
                if '.' in r['property']:        # record field
                    field = r['property'].split('.')[1].split(' ')[0].lower()
                    m = re.search(field + r'\s*=>\s*([^;]*);', txt, re.I)
                    self.assertIsNotNone(m, (subj, r, txt))
                    txt = m.group(1)
                if not r['value']:
                    continue
                lo, hi = [float(x) for x in r['value'].split('..')]
                vals = self.numbers(txt, r['unit'])
                self.assertTrue(any(abs(v - lo) < 1e-9 * max(1, abs(lo)) for v in vals), (subj, r, txt, vals))
                self.assertTrue(any(abs(v - hi) < 1e-9 * max(1, abs(hi)) for v in vals), (subj, r, txt, vals))
                n += 1
        self.assertGreater(n, 0)

    def test_equations_reproduce_bands(self):
        for subj in sorted(os.listdir(os.path.join(ROOT, 'subjects', 'aadl'))):
            f = os.path.join(ROOT, 'subjects', 'aadl', subj, f'{subj}_mms.json')
            if not os.path.isfile(f):
                continue
            for s in json.load(open(f)):
                el = {e['id']: e for m in s['models'] for e in m['elements']}
                syms = [e['symbol'] for e in el.values()]
                self.assertEqual(len(syms), len(set(syms)))
                eqs = {}
                for r in s['consistency_relations']:
                    if r['operator'] == 'affine':
                        eqs.setdefault(r['to_element_id'], []).append(r)
                for t, rs in eqs.items():
                    lo = hi = 0.0
                    for r in rs:
                        e = el[r['from_element_id']]
                        a = r['affine_coeff']
                        self.assertGreaterEqual(a, 0)
                        x0, x1 = ((e['uncertainty']['min'], e['uncertainty']['max']) if 'uncertainty' in e
                                  else (e['fixed_value'], e['fixed_value']))
                        lo += a * x0
                        hi += a * x1
                    self.assertAlmostEqual(lo, el[t]['uncertainty']['min'], places=9)
                    self.assertAlmostEqual(hi, el[t]['uncertainty']['max'], places=9)
                    self.assertEqual(len({r['expression'] for r in rs}), 1)


if __name__ == '__main__':
    unittest.main()
