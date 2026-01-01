"""Adapter for icsa_reconvergence_scenarios v0.2.1 (scenarios/<name>/graph.csv, role binding|element).

Differences from v0.2 handled here:
  * only role=binding rows are nodes/edges; role=element rows (matrix entries, record-constructor
    fields, class-level parameters) are ignored, as the README requires;
  * `value` is now given for 845 of 1165 binding rows (compiler / inlined / binding / library-default);
    a given value is used as the nominal, and my own evaluation of the expression is compared to it
    (see check_values) as an independent test of the evaluator;
  * pure library functions are inlined from functions/*.mo (convertResistance, convertAlpha);
    brushVoltageDrop (if/record arguments) is not inlined: a node that calls it is an opaque constant
    when nothing uncertain reaches its arguments, otherwise unresolved;
  * units: graph.csv has none; taken from the scenario's params.csv / intervals.csv where present.
"""
import csv, glob, json, math, os, re
from graph_load import GraphSystem, resolve_if, LIT, PURE, _match
from bindings import ID, sym, KEYWORDS, CONSTS
from mo_parse import split_top

RECON3 = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'recon4', 'icsa_reconvergence_scenarios_v0.2.2')   # verified v0.2.2 (data equals v0.2.1)

INLINE = {
    'convertAlpha': (['alpha1', 'T2', 'T1'], 'alpha1/(1 + alpha1*(T2 - T1))', {'T1': '293.15'}),
    'convertResistance': (['RRef', 'TRef', 'alpha20', 'T'],
                          'RRef*(1 + convertAlpha(alpha20, TRef)*(T - TRef))', {}),
}


def inline_calls(text):
    """textually inline the pure library functions, arguments substituted, recursively"""
    for _ in range(6):
        m = None
        for mm in re.finditer(r'(?:[A-Za-z_][\w]*\.)*(convertResistance|convertAlpha)\s*\(', text):
            m = mm; break
        if not m: return text
        name = m.group(1); i0 = m.end() - 1
        j = _match(text, i0)
        args = [a.strip() for a in split_top(text[i0 + 1:j], ',')]
        formals, body, defaults = INLINE[name]
        env = dict(defaults)
        env.update(dict(zip(formals, args)))
        b = body
        for f in sorted(formals, key=len, reverse=True):
            b = re.sub(r'(?<![\w.])' + re.escape(f) + r'(?![\w])', '(' + env[f] + ')', b)
        text = text[:m.start()] + '(' + b + ')' + text[j + 1:]
    return text


def folders():
    return [(os.path.basename(d), d) for d in sorted(glob.glob(os.path.join(RECON3, 'scenarios', '*')))]


class Graph3(GraphSystem):
    def __init__(self, short, d):
        self.cls, self.short, self.dir = 'strong', short, d
        sj = json.load(open(os.path.join(d, 'system.json'), encoding='utf-8'))
        self.name = (sj.get('source') or {}).get('fqn') or sj['system']
        # system.json 'system' may be the short name; the package README gives the fully qualified one
        self.nodes = {m['id']: dict(model_id=m['id'], type=m['type'], domain='') for m in sj['models']}
        units = {}
        for fn, kcol in (('params.csv', 'name'), ('intervals.csv', 'name')):
            p = os.path.join(d, fn)
            if os.path.exists(p):
                for r in csv.DictReader(open(p, encoding='utf-8')):
                    if r.get('unit'):
                        k = r[kcol] if not r.get('owner') else f"{r['owner']}.{r[kcol]}"
                        units.setdefault(k, r['unit'])
        rows = list(csv.DictReader(open(os.path.join(d, 'graph.csv'), encoding='utf-8')))
        self.rows, self.given = {}, {}
        for r in rows:
            if r['role'] != 'binding' or r['node'] in self.rows: continue
            okind = {'class-parameter': 'model'}.get(r['owner_kind'], r['owner_kind'])
            self.rows[r['node']] = dict(
                node=r['node'], kind=okind, binding=inline_calls(r['expression']), raw_expression=r['expression'],
                depends_on=r['depends_on'], value=r['value'], unit=units.get(r['node'], ''),
                interval_root='root' if r['is_interval_root'] == 'yes' else '', lower=r['lower'], upper=r['upper'],
                tier=r['tier'], rule=r['rule'], unresolved_calls='', value_source=r['value_source'])
            if r['value'] not in ('', None):
                try: self.given[r['node']] = float(r['value'])
                except ValueError: pass
        self.records = {k.split('.')[0] for k, r in self.rows.items() if r['kind'] == 'record'}
        self.iv = {}
        for k, r in self.rows.items():
            if r['interval_root'] == 'root':
                self.iv[k] = dict(name=k, value=r['value'], lower=r['lower'], upper=r['upper'], tier=r['tier'],
                                  rule=r['rule'], unit=r['unit'], reference='', owner_kind=r['kind'])
        self.top = {k for k, r in self.iv.items() if r['owner_kind'] in ('system', 'record')}
        self._nom = {}; self.unresolved = {}; self.assumed = []
        self._build()

    def _nominal(self, node):
        if node in self._nom: return self._nom[node]
        if node in self.given and not getattr(self, '_use_eval', False):
            # nominal from the package (compiler / inlined / literal); roots are overridden by the piecewise
            # checker through self._nom, which is consulted first
            self._nom[node] = self.given[node]
            return self._nom[node]
        return super()._nominal(node)

    def check_values(self):
        """independent test: evaluate every valued binding from its arguments' given values and compare"""
        bad, n = [], 0
        saved = dict(self._nom)
        for node, gv in self.given.items():
            r = self.rows[node]
            if LIT.match(r['binding']): continue
            try:
                q, args, other = self._qual(node)
                if any(k in ('unresolved',) for k, _ in other): continue
                if any(k == 'function' and t.split('.')[-1] not in PURE for k, t in other): continue
                if not all(isinstance(self._nominal(a), float) or isinstance(self._nominal(a), str) for a in args): continue
                v = self._eval(q, args)
                if not isinstance(v, float): continue
                n += 1
                if abs(v - gv) > 1e-8 * max(1.0, abs(gv)): bad.append((node, v, gv))
            except Exception:
                continue
        self._nom = saved
        return n, bad


def load_all():
    return [Graph3(n, d) for n, d in folders()]


class Graph4(Graph3):
    """v0.2.2 consumer view with the conversion rules made explicit.

    value_source per binding node: the package's (compiler|inlined|binding|library-default) when it gives a
    number; 'consumer-evaluated' when I evaluated the expression from its arguments; '' otherwise.
    INFERRED = depends (transitively, through binding rows) on a VectorGroup-derived string that I read off the
    type name. `category` classifies every binding row that is not a numeric scalar source."""

    def __init__(self, short, d):
        super().__init__(short, d)
        self.vsrc = {}
        for k, r in self.rows.items():
            v = self._nominal(k)
            if k in self.given: self.vsrc[k] = r['value_source'] or 'given'
            elif isinstance(v, float): self.vsrc[k] = 'consumer-evaluated'
            else: self.vsrc[k] = ''
        succ = {}
        for k, r in self.rows.items():
            for a in filter(None, r['depends_on'].split(';')):
                if a in self.rows: succ.setdefault(a, []).append(k)
        self.inferred = set()
        st = [n for n, _ in self.assumed]
        self.inferred.update(st)
        while st:
            x = st.pop()
            for y in succ.get(x, ()):
                if y not in self.inferred: self.inferred.add(y); st.append(y)
        self.succ_struct = succ
        self.category = {k: self._category(k) for k in self.rows}
        # structure-only system: the package supplies no compiler value anywhere
        vs = {r['value_source'] for r in self.rows.values() if r['value_source']}
        self.structure_only = 'compiler' not in vs      # producer README: no compiler-supplied values -> structure only

    def _category(self, k):
        v = self._nominal(k); e = self.rows[k]['binding']
        if isinstance(v, float): return 'numeric'
        if k in [a for a, _ in self.assumed]: return 'string (VectorGroup substring)'
        if re.search(r'\bfill\(|\bzeros\(|\bones\(', e): return 'array-valued (fill/zeros)'
        if e.strip()[:1] in '[{': return 'matrix/array literal'
        if re.search(r'^\s*"', e) or 'Strings.' in e: return 'string'
        if re.search(r'^\s*(true|false)\s*$', e) or re.search(r'==|<>|\band\b|\bor\b|\bnot\b', e): return 'boolean'
        if e.strip() == '': return 'no expression'
        if re.search(r'\.Types\.', e) or re.fullmatch(r'\s*[A-Za-z_]\w*(\.[A-Za-z_]\w*)+\s*', e): return 'enum / record reference'
        if re.search(r'[A-Za-z_][\w.]*\(', e): return 'call / constructor not evaluable'
        return 'other non-numeric'


def load_all4():
    return [Graph4(n, d) for n, d in folders()]
