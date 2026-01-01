"""Minimal Modelica declaration parser: enough to read parameter bindings from
the model body of an MSL example (before its equation section).

Not a full Modelica grammar. It handles: comments, string comments, multi-line
declarations, nested modifications ``i(start=0, fixed=true)``, prefixes, array
dimensions on types/instances, trailing annotations. Anything it cannot read is
returned as an unparsed statement so the caller can count it.
"""
import re

PREFIX = {'parameter', 'constant', 'final', 'input', 'output', 'replaceable',
          'outer', 'inner', 'flow', 'stream', 'discrete', 'redeclare',
          'protected', 'public', 'each'}
KEYWORDS = {'if', 'then', 'else', 'elseif', 'and', 'or', 'not', 'true', 'false'}


def strip_comments(src):
    """Remove // and /* */ comments; blank out string contents (keep quotes)."""
    out, i, n = [], 0, len(src)
    while i < n:
        c = src[i]
        if c == '"':
            j = i + 1
            while j < n and src[j] != '"':
                j += 2 if src[j] == '\\' else 1
            out.append('""')
            i = j + 1
        elif src.startswith('//', i):
            while i < n and src[i] != '\n':
                i += 1
        elif src.startswith('/*', i):
            j = src.find('*/', i + 2)
            i = n if j < 0 else j + 2
        else:
            out.append(c)
            i += 1
    return ''.join(out)


def split_top(s, sep):
    """Split s on sep at bracket depth 0."""
    parts, depth, cur = [], 0, []
    for c in s:
        if c in '([{':
            depth += 1
        elif c in ')]}':
            depth -= 1
        if c == sep and depth == 0:
            parts.append(''.join(cur))
            cur = []
        else:
            cur.append(c)
    parts.append(''.join(cur))
    return parts


def match_paren(s, i):
    """s[i] == '(' -> index of matching ')'."""
    depth = 0
    for j in range(i, len(s)):
        if s[j] == '(':
            depth += 1
        elif s[j] == ')':
            depth -= 1
            if depth == 0:
                return j
    raise ValueError('unbalanced parenthesis')


def body_statements(src):
    """Statements of the model body before equation/algorithm sections."""
    t = strip_comments(src)
    m = re.search(r'\b(model|block|connector|record|class)\s+\w+', t)
    t = t[m.end():]
    # cut at the first top-level equation/algorithm section keyword
    cut = re.search(r'(^|\s)(initial\s+equation|equation|initial\s+algorithm|algorithm)\s', t)
    if cut:
        t = t[:cut.start()]
    stmts = [s.strip() for s in split_top(t, ';')]
    return [re.sub(r'\s+', ' ', s) for s in stmts if s.strip()]


def strip_annotation(s):
    """Remove trailing 'annotation(...)' and empty string comments."""
    while True:
        m = None
        for mm in re.finditer(r'\bannotation\s*\(', s):
            m = mm
            break
        if not m:
            break
        j = match_paren(s, m.end() - 1)
        s = s[:m.start()] + s[j + 1:]
    return re.sub(r'""', '', s).strip()


def parse_mods(s, prefix=''):
    """'(final R=R, i(start=0))' inner text -> [(path, expr_or_None)]"""
    out = []
    for item in split_top(s, ','):
        item = item.strip()
        if not item:
            continue
        toks = item.split()
        while toks and toks[0] in PREFIX:
            item = item[len(toks[0]):].lstrip()
            toks = item.split()
        if item.startswith('redeclare'):
            continue
        m = re.match(r'([A-Za-z_][\w\.]*)\s*(.*)$', item, re.S)
        if not m:
            out.append((prefix + '?', item))
            continue
        name, rest = m.group(1), m.group(2).strip()
        path = prefix + name
        if rest.startswith('('):
            j = match_paren(rest, 0)
            out.extend(parse_mods(rest[1:j], path + '.'))
            rest = rest[j + 1:].strip()
        if rest.startswith('='):
            out.append((path, rest[1:].strip()))
        elif not out or not out[-1][0].startswith(path):
            out.append((path, None))
    return out


DECL = re.compile(
    r'^((?:(?:%s)\s+)*)([A-Za-z_][\w\.]*)\s*(\[[^\]]*\])?\s+([A-Za-z_]\w*)\s*(\[[^\]]*\])?\s*(.*)$'
    % '|'.join(sorted(PREFIX)), re.S)


def parse_decl(stmt):
    """-> dict(prefixes, type, name, mods=[(path,expr)], binding) or None"""
    s = strip_annotation(stmt)
    if not s:
        return None
    first = s.split()[0]
    if first in ('extends', 'import', 'annotation', 'function', 'type', 'end'):
        return None
    m = DECL.match(s)
    if not m:
        return None
    pre, typ, _d1, name, _d2, rest = m.groups()
    prefixes = set(pre.split())
    rest = rest.strip()
    mods, binding = [], None
    if rest.startswith('('):
        j = match_paren(rest, 0)
        mods = parse_mods(rest[1:j])
        rest = rest[j + 1:].strip()
    if rest.startswith('='):
        binding = rest[1:].strip()
    return dict(prefixes=prefixes, type=typ, name=name, mods=mods, binding=binding, raw=s)
