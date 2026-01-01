"""Parser for the AADL subset needed by the flow latency mapping (subjects/aadl/MAPPING.md, section 8).

Reads AADL text and returns plain data: packages with classifiers, features, subcomponents, connections,
flow specifications, flow implementations, end-to-end flows and property associations. Every property
association keeps its file and line. Annex blocks are skipped. Names are kept as written; lookups use
lower case (AADL is case-insensitive).

Nothing here interprets property semantics; tools/aadl/instance.py and latency.py do that.
"""
import re

KEYWORDS_CATEGORY = {'abstract', 'bus', 'data', 'device', 'memory', 'process', 'processor', 'subprogram',
                     'system', 'thread', 'virtual', 'feature'}
TIME_MS = {'ps': 1e-9, 'ns': 1e-6, 'us': 1e-3, 'ms': 1.0, 'sec': 1e3, 'min': 6e4, 'hr': 3.6e6}
SIZE_BYTES = {'bits': 1 / 8, 'bytes': 1.0, 'kbyte': 1e3, 'mbyte': 1e6, 'gbyte': 1e9, 'tbyte': 1e12,
              'kibyte': 1024.0, 'mibyte': 1024.0 ** 2, 'gibyte': 1024.0 ** 3, 'tibyte': 1024.0 ** 4}

_TOKEN = re.compile(r'''
    (?P<annex>\{\*\*.*?\*\*\})
  | (?P<comment>--[^\n]*)
  | (?P<ws>[ \t\r\f\v]+)
  | (?P<nl>\n)
  | (?P<string>"[^"]*")
  | (?P<number>\d[\d_]*(?:\.\d[\d_]*)?(?:[eE][+-]?\d+)?)
  | (?P<ident>[A-Za-z][A-Za-z0-9_]*)
  | (?P<sym><->|->|\+=>|=>|::|\.\.|-\[|\]->|[{}()\[\];:,.*+\-])
''', re.S | re.X)


class ParseError(Exception):
    pass


class Tok:
    __slots__ = ('kind', 'text', 'line')

    def __init__(self, kind, text, line):
        self.kind, self.text, self.line = kind, text, line

    def __repr__(self):
        return f'{self.kind}:{self.text}@{self.line}'


def tokenize(text):
    toks, line, pos = [], 1, 0
    while pos < len(text):
        m = _TOKEN.match(text, pos)
        if not m:
            raise ParseError(f'line {line}: cannot tokenize {text[pos:pos + 20]!r}')
        kind = m.lastgroup
        s = m.group()
        if kind in ('ident', 'number', 'string', 'sym'):
            toks.append(Tok(kind, s, line))
        line += s.count('\n')
        pos = m.end()
    toks.append(Tok('eof', '', line))
    return toks


class Value(dict):
    """A property value: {'k': kind, ...}. Kinds: num (v, unit), range (lo, hi), rec (fields), list (items),
    ref (path), cls (qname), enum (name), bool, str."""


class Parser:
    def __init__(self, text, file):
        self.t = tokenize(text)
        self.i = 0
        self.file = file

    # ---- token helpers
    def peek(self, k=0):
        return self.t[self.i + k]

    def low(self, k=0):
        return self.peek(k).text.lower()

    def next(self):
        tok = self.t[self.i]
        self.i += 1
        return tok

    def accept(self, *texts):
        if self.low() in texts:
            return self.next()
        return None

    def expect(self, *texts):
        tok = self.next()
        if tok.text.lower() not in texts:
            raise ParseError(f'{self.file}:{tok.line}: expected {texts}, got {tok.text!r}')
        return tok

    def ident(self):
        tok = self.next()
        if tok.kind != 'ident':
            raise ParseError(f'{self.file}:{tok.line}: expected identifier, got {tok.text!r}')
        return tok.text

    def skip_to_semi(self):
        depth = 0
        while True:
            tok = self.next()
            if tok.kind == 'eof':
                raise ParseError(f'{self.file}: unexpected end of file')
            if tok.text in '([{':
                depth += 1
            elif tok.text in ')]}':
                depth -= 1
            elif tok.text == ';' and depth <= 0:
                return

    def qname(self):
        """a::b::c or a::b.impl or name.impl -> string as written"""
        parts = [self.ident()]
        while self.peek().text == '::':
            self.next()
            parts.append(self.ident())
        s = '::'.join(parts)
        if self.peek().text == '.' and self.peek(1).kind == 'ident':
            self.next()
            s += '.' + self.ident()
        return s

    def path(self):
        parts = [self.ident()]
        while self.peek().text == '.' and self.peek(1).kind == 'ident':
            self.next()
            parts.append(self.ident())
        return '.'.join(parts)

    # ---- files and packages
    def parse_file(self):
        pkgs = []
        while self.peek().kind != 'eof':
            if self.low() == 'package':
                pkgs.append(self.package())
            elif self.low() == 'property' and self.low(1) == 'set':
                # property set: skipped (MAPPING.md section 8), up to "end <name> ;"
                self.next(); self.next()
                psname = self.ident().lower()
                while not (self.low() == 'end' and self.low(1) == psname and self.peek(2).text == ';'):
                    if self.peek().kind == 'eof':
                        raise ParseError(f'{self.file}: property set {psname} not closed')
                    self.next()
                self.next(); self.next(); self.next()
            else:
                tok = self.next()
                raise ParseError(f'{self.file}:{tok.line}: unexpected {tok.text!r} at top level')
        return pkgs

    def package(self):
        line = self.expect('package').line
        name = self.qname()
        pkg = {'name': name, 'file': self.file, 'line': line, 'with': [], 'classifiers': [],
               'properties': []}
        while True:
            lw = self.low()
            if lw in ('public', 'private'):
                self.next()
            elif lw == 'with':
                self.next()
                while True:
                    pkg['with'].append(self.qname())
                    if not self.accept(','):
                        break
                self.expect(';')
            elif lw == 'renames':
                self.skip_to_semi()
            elif lw == 'annex':
                self.skip_to_semi()
            elif lw == 'properties' and self.low(1) != '':
                # package-level property associations (rare)
                self.next()
                while self.low() not in ('end',):
                    pkg['properties'].append(self.prop_assoc())
            elif lw == 'end':
                self.next()
                self.qname()
                self.expect(';')
                return pkg
            elif self.peek().kind == 'ident' and self.low(1) == 'renames':
                self.skip_to_semi()
            else:
                pkg['classifiers'].append(self.classifier(name))

    def category(self):
        a = self.next().text.lower()
        if a in ('virtual', 'thread', 'subprogram', 'feature') and self.low() in ('bus', 'processor', 'group'):
            a = a + ' ' + self.next().text.lower()
        return a

    def classifier(self, pkgname):
        line = self.peek().line
        cat = self.category()
        if cat not in ('abstract', 'bus', 'data', 'device', 'memory', 'process', 'processor', 'subprogram',
                       'system', 'thread', 'virtual bus', 'virtual processor', 'thread group',
                       'subprogram group', 'feature group'):
            raise ParseError(f'{self.file}:{line}: unknown classifier category {cat!r}')
        is_impl = bool(self.accept('implementation'))
        if cat == 'feature group' and self.low() == 'type':
            self.next()
        name = self.ident()
        if is_impl:
            self.expect('.')
            name = name + '.' + self.ident()
        c = {'category': cat, 'name': name, 'impl': is_impl, 'package': pkgname, 'file': self.file,
             'line': line, 'extends': None, 'features': [], 'flow_specs': [], 'subcomponents': [],
             'connections': [], 'flow_impls': [], 'etefs': [], 'properties': [], 'modes': []}
        if self.accept('extends'):
            c['extends'] = self.qname()
            if self.peek().text == '(':
                self.skip_parens()
        if self.low() == 'inverse':                      # feature group type ... inverse of X
            self.next()
            self.expect('of')
            c['inverse_of'] = self.qname()
        while True:
            lw = self.low()
            if lw == 'end':
                self.next()
                self.qname()
                self.expect(';')
                return c
            self.next()
            if lw == 'features':
                self.section(c, self.feature, 'features')
            elif lw == 'flows':
                self.section(c, lambda: self.flow(c), None)
            elif lw == 'subcomponents':
                self.section(c, self.subcomponent, 'subcomponents')
            elif lw == 'connections':
                self.section(c, self.connection, 'connections')
            elif lw == 'properties':
                while not self.at_section_start():
                    c['properties'].append(self.prop_assoc())
            elif lw == 'modes':
                while not self.at_section_start():
                    start = self.peek()
                    if start.kind == 'ident' and self.low(1) == ':' and 'mode' in (self.low(2), self.low(3)):
                        c['modes'].append(start.text)
                    self.skip_to_semi()
            elif lw in ('prototypes', 'calls', 'internal', 'processor', 'requires'):
                if lw == 'internal' or lw == 'processor':
                    self.expect('features')
                if lw == 'requires':
                    self.expect('modes')
                    continue
                while not self.at_section_start():
                    self.skip_to_semi()
            elif lw == 'annex':
                self.skip_to_semi()
            elif lw == 'none':
                self.expect(';')
            else:
                raise ParseError(f'{self.file}:{self.peek(-1).line}: unexpected {lw!r} in {name}')

    SECTIONS = ('features', 'flows', 'subcomponents', 'connections', 'properties', 'modes', 'prototypes',
                'calls', 'annex', 'end', 'internal', 'requires')

    def at_section_start(self):
        lw = self.low()
        if lw == 'processor' and self.low(1) == 'features':
            return True
        return lw in self.SECTIONS and self.low(1) != ':' and self.low(1) != '=>'

    def section(self, c, fn, field):
        while not self.at_section_start():
            if self.low() == 'none':
                self.next()
                self.expect(';')
                continue
            d = fn()
            if field:
                c[field].append(d)

    def skip_parens(self):
        depth = 0
        while True:
            tok = self.next()
            if tok.text in '([':
                depth += 1
            elif tok.text in ')]':
                depth -= 1
                if depth == 0:
                    return

    def inline_props(self):
        props = []
        if self.peek().text == '{':
            self.next()
            while self.peek().text != '}':
                props.append(self.prop_assoc())
            self.next()
        return props

    def in_modes(self):
        if self.low() == 'in' and self.low(1) == 'modes':
            self.next()
            self.next()
            self.skip_parens()
            return True
        return False

    # ---- features
    def feature(self):
        tok = self.next()
        name, line = tok.text, tok.line
        self.expect(':')
        refined = False
        if self.accept('refined'):
            self.expect('to')
            refined = True
        direction = ''
        if self.low() in ('in', 'out'):
            direction = self.next().text.lower()
            if direction == 'in' and self.low() == 'out':
                self.next()
                direction = 'in out'
        kind = []
        while self.low() in ('event', 'data', 'port', 'feature', 'group', 'parameter', 'requires', 'provides',
                             'bus', 'access', 'subprogram', 'virtual'):
            kind.append(self.next().text.lower())
        kind = ' '.join(kind)
        cls = None
        if self.peek().kind == 'ident' and self.low() not in ('inverse',):
            cls = self.qname()
        if self.accept('inverse'):
            self.expect('of')
            self.qname()
        if self.peek().text == '[':
            self.skip_parens()
        props = self.inline_props()
        self.expect(';')
        return {'name': name, 'line': line, 'direction': direction, 'kind': kind, 'classifier': cls,
                'refined': refined, 'properties': props, '_type': 'feature'}

    # ---- subcomponents
    def subcomponent(self):
        tok = self.next()
        name, line = tok.text, tok.line
        self.expect(':')
        refined = False
        if self.accept('refined'):
            self.expect('to')
            refined = True
        cat = self.category()
        cls = None
        if self.peek().kind == 'ident' and self.low() not in ('in',):
            cls = self.qname()
        if self.peek().text == '(':
            self.skip_parens()
        if self.peek().text == '[':
            self.skip_parens()
        props = self.inline_props()
        self.in_modes()
        self.expect(';')
        return {'name': name, 'line': line, 'category': cat, 'classifier': cls, 'refined': refined,
                'properties': props, '_type': 'subcomponent'}

    # ---- connections
    def connection(self):
        tok = self.next()
        name, line = tok.text, tok.line
        self.expect(':')
        refined = False
        if self.accept('refined'):
            self.expect('to')
            refined = True
        kind = []
        while self.low() in ('port', 'feature', 'group', 'bus', 'data', 'access', 'parameter', 'subprogram',
                             'virtual'):
            kind.append(self.next().text.lower())
        kind = ' '.join(kind)
        src = dst = None
        bidir = False
        if self.peek().text != '{':
            src = self.path()
            arrow = self.next().text
            if arrow not in ('->', '<->'):
                raise ParseError(f'{self.file}:{line}: connection {name}: expected arrow, got {arrow!r}')
            bidir = arrow == '<->'
            dst = self.path()
        props = self.inline_props()
        self.in_modes()
        self.expect(';')
        return {'name': name, 'line': line, 'kind': kind, 'src': src, 'dst': dst, 'bidirectional': bidir,
                'refined': refined, 'properties': props, '_type': 'connection'}

    # ---- flows
    def flow(self, c):
        tok = self.next()
        name, line = tok.text, tok.line
        self.expect(':')
        if self.accept('refined'):
            self.expect('to')
        if self.low() == 'end':
            self.next()
            self.expect('to')
            self.expect('end')
            self.expect('flow')
            elems = [self.path()]
            while self.accept('->'):
                elems.append(self.path())
            props = self.inline_props()
            self.in_modes()
            self.expect(';')
            c['etefs'].append({'name': name, 'line': line, 'elements': elems, 'properties': props,
                               '_type': 'etef'})
            return
        self.expect('flow')
        kind = self.next().text.lower()
        if kind not in ('source', 'sink', 'path'):
            raise ParseError(f'{self.file}:{line}: flow kind {kind!r}')
        elems = []
        if self.peek().text not in ('{', ';'):
            elems.append(self.path())
            while self.accept('->'):
                elems.append(self.path())
        props = self.inline_props()
        self.in_modes()
        self.expect(';')
        if c['impl']:
            c['flow_impls'].append({'name': name, 'line': line, 'kind': kind, 'elements': elems,
                                    'properties': props, '_type': 'flow_impl'})
        else:
            if kind == 'source':
                fin, fout = None, (elems[0] if elems else None)
            elif kind == 'sink':
                fin, fout = (elems[0] if elems else None), None
            else:
                fin, fout = elems[0], elems[-1]
            c['flow_specs'].append({'name': name, 'line': line, 'kind': kind, 'in': fin, 'out': fout,
                                    'properties': props, '_type': 'flow_spec'})

    # ---- property associations and values
    def prop_assoc(self):
        tok = self.peek()
        line = tok.line
        name = self.qname() if self.peek(1).text == '::' else self.ident()
        op = self.next().text
        if op not in ('=>', '+=>'):
            raise ParseError(f'{self.file}:{line}: expected => in property association, got {op!r}')
        if self.accept('constant'):
            pass
        value = self.value()
        applies = None
        if self.low() == 'applies':
            self.next()
            self.expect('to')
            applies = [self.path()]
            while self.accept(','):
                applies.append(self.path())
        self.in_modes()
        if self.low() == 'in' and self.low(1) == 'binding':
            self.next()
            self.next()
            self.skip_parens()
        end = self.expect(';')
        return {'name': name, 'lname': name.lower().split('::')[-1], 'qname': name.lower(), 'value': value,
                'applies_to': applies, 'file': self.file, 'line': line, 'end_line': end.line,
                'append': op == '+=>'}

    def value(self):
        v = self.single_value()
        if self.peek().text == '..':
            self.next()
            hi = self.single_value()
            if self.low() == 'delta':
                self.next()
                self.single_value()
            v = Value(k='range', lo=v, hi=hi)
        return v

    def single_value(self):
        tok = self.peek()
        if tok.text == '[':
            self.next()
            fields = {}
            while self.peek().text != ']':
                f = self.ident()
                self.expect('=>')
                fields[f.lower()] = self.value()
                self.expect(';')
            self.next()
            return Value(k='rec', fields=fields, line=tok.line)
        if tok.text == '(':
            self.next()
            items = []
            while self.peek().text != ')':
                items.append(self.value())
                if not self.accept(','):
                    break
            self.expect(')')
            return Value(k='list', items=items, line=tok.line)
        if tok.text in ('-', '+'):
            self.next()
            v = self.single_value()
            if tok.text == '-' and v['k'] == 'num':
                v['v'] = -v['v']
            return v
        if tok.kind == 'number':
            self.next()
            num = float(tok.text.replace('_', ''))
            unit = None
            if self.peek().kind == 'ident' and self.low() not in ('applies', 'in', 'delta'):
                unit = self.next().text
            return Value(k='num', v=num, unit=unit, line=tok.line)
        if tok.kind == 'string':
            self.next()
            return Value(k='str', v=tok.text[1:-1], line=tok.line)
        lw = tok.text.lower()
        if lw == 'reference':
            self.next()
            self.expect('(')
            p = self.path()
            self.expect(')')
            return Value(k='ref', path=p, line=tok.line)
        if lw == 'classifier':
            self.next()
            self.expect('(')
            q = self.qname()
            self.expect(')')
            return Value(k='cls', qname=q, line=tok.line)
        if lw in ('true', 'false'):
            self.next()
            return Value(k='bool', v=lw == 'true', line=tok.line)
        if tok.kind == 'ident':
            q = self.qname()
            return Value(k='enum', name=q, line=tok.line)
        raise ParseError(f'{self.file}:{tok.line}: unexpected {tok.text!r} in property value')


def parse_text(text, file='<text>'):
    return Parser(text, file).parse_file()


def parse_file(path, label=None):
    with open(path, encoding='utf-8', errors='replace') as f:
        return parse_text(f.read(), label or path)


def to_ms(v):
    """A num value with a time unit -> ms. Raises on a missing or unknown unit."""
    if v['k'] != 'num':
        raise ValueError(f'not a number: {v}')
    u = (v.get('unit') or '').lower()
    if u not in TIME_MS:
        raise ValueError(f'unknown or missing time unit {v.get("unit")!r} (line {v.get("line")})')
    return v['v'] * TIME_MS[u]


def to_bytes(v):
    u = (v.get('unit') or '').lower()
    if u not in SIZE_BYTES:
        raise ValueError(f'unknown size unit {v.get("unit")!r} (line {v.get("line")})')
    return v['v'] * SIZE_BYTES[u]


def range_ms(v):
    """A Time_Range (or a single time) -> (lo, hi) in ms."""
    if v['k'] == 'range':
        return to_ms(v['lo']), to_ms(v['hi'])
    t = to_ms(v)
    return t, t
