#!/usr/bin/env python3
"""make_numbers.py: build the paper's numbers and figures from stamped outputs only.

    python tools/make_numbers.py SPEC.json [--outdir paper/icsa2027/generated] [--root REPO] [--check]

Writes, into OUTDIR (git-ignored):
  numbers.tex                one \\newcommand per paper number (SPEC "numbers", plus the figure macros)
  <figure>.pdf               each SPEC "figure", built by pdflatex from its figsrc TeX with the emitted data,
                             the source stamp recorded in the PDF metadata (/Subject, /Keywords)
and the figure data files named in SPEC (figsrc/data/*.csv), which the figure TeX reads.

The stamp rules are specified in docs/PROVENANCE.md, Provenance stamps. This script implements them.
Every value comes from an output named in SPEC. Nothing is ever typed by hand, and there is no fallback or
placeholder. An output is stamped in one of two accepted forms:
  (H) header stamp: the line `mmscore.runProvenance` writes,
        # provenance analysis=<sha> [(DIRTY WORKING TREE)] core=<sha> declared=<sha> pin_ok=<0|1> ...
      as one of the leading '#' lines of a CSV/TSV/TXT/JSONL, or for a JSON document a top-level "provenance"
      (that string, or an object with analysis_commit / analysis_dirty / core_commit / pin_ok). An optional
      `generator=<path>` field (a derived output naming its own generator) must be one of the spec's generators;
  (R) per-row stamp: a `code_commit` column (CSV/TSV), or key (JSONL rows, JSON document), whose value is
      `<sha>` or `<sha>+dirty`. Every row that supplies the number is checked: for `value`, `sum`, `min` and
      `max`, the matched rows; for `count`, the matched rows, or every row when none match.
If an output carries both forms, both are checked.

An entry may name `rev`, a git revision such as a branch name. The output is then read with
`git show <rev>:<file>`. The commit that counts is still the one in the stamp, never the one in the spec.

The run FAILS if any entry or figure
  - names an output that does not exist, or one with neither stamp form;
  - has a header stamp from a dirty working tree, or with pin_ok = 0, or naming a generator not in the spec;
  - has a supplying row with an empty `code_commit`, or one marked +dirty;
  - has a stamped commit (header or row) that this repository does not know;
  - has a generator (SPEC `generator`: a path or a list of paths) that does not exist in a stamped commit,
    i.e. it was not committed when the output was made. With `row_generator` (a derived table whose rows carry
    the commits of the upstream runs), `generator` is checked at the header commit and `row_generator` at every
    row commit;
  - has a selector matching no row or more than one row (for `value`), or a non-numeric value;
  - repeats a macro name, or uses a macro name that is not letters only;
  - (figures) lacks a value the figure needs, or pdflatex fails.
A failed run writes nothing, and REMOVES an existing numbers.tex and the figure PDFs in OUTDIR, so the paper cannot
compile with stale numbers.

--check evaluates everything and writes nothing (no pdflatex). It compares each emitted figure data file with the
COMMITTED version of that file (git show HEAD:<data>; the committed computed data, so any later change in the
upstream results appears), value by value at the committed file's rounding, row order and pair sets included, and
reports every difference as a FINDING. Exit codes: 0 = all good, 1 = failures, 2 = no failures but findings.
Both modes also print `FINDING (data)` lines: facts about the emitted data that the spec asks to see (ratios
below 1 in rq2_rel; pairs at different rows in a dataset and its `same_rows_as` dataset; a fixed-row figure
annotation whose row does not hold the stated pair or value). They are reported only: they never fail the run,
never change the exit code, and nothing is moved or changed because of them.

SPEC (JSON): {"numbers": [ENTRY, ...], "datasets": [DATASET, ...], "figsrc": "paper/icsa2027/figsrc"}
  ENTRY:   {"macro": "RqTwoPartsResolved", "claim": "...", "file": "path/x.csv", "rev": "phase2-results" (optional),
            "generator": "path/gen.m" or [..], "row_generator": [..] (optional), "column": "...",
            "where": {"col": "value"}, "agg": "value" | "count" | "sum" | "min" | "max" | "groups",
            "format": "{:.3g}"}
           optional "where_re": {"col": "regex"} (re.search on the cell); agg "groups" counts the distinct values of
           "group": [cols] among the selected rows, and with "all_where": {"col": "value"} only the groups ALL of
           whose selected rows match it (e.g. rules on which every site has no event).
  DATASET: {"name": "rq1_pairs", "builder": "rq1_pairs" | "rq1_single" | "rq2_pairs" | "rq2_joint" | "rq2_rel",
            "source": {"file": ..., "rev": ..., "at_least": "<commit rev must contain>" (optional),
                       "generator": [..], "row_generator": [..]},
            "data": "paper/icsa2027/figsrc/data/rq1_pairs.csv", "same_rows_as": "rq1_pairs" (optional)}
  ANNOTATION (SPEC "annotations"): {"figure": "rq2_rel.tex", "text": "greedy n/a", "y": 10, "pair": "ROB-1",
            "nan": ["greedy"], "differ": [["causa", "affine"]]}: a node at (axis cs:x,y) whose text contains
            `text`; the row y of the figure's data must hold `pair`, with the `nan` columns nan and each `differ`
            pair of columns different. Or, for a note placed off-row with arrows, "arrows": [{"y": 13, "pair":
            "WIND-2"}, ..] instead of y/pair: arrows drawn from the note must end at exactly those rows. Optional
            "not_one": [cols] with "tol" (the value must be farther than tol from 1), and "complete": true (every
            row meeting the differ / not_one criteria must be pointed at).
  landscapes (optional): {"renderer": "<figsrc>/landscape/render_landscape.py", "data": "<figsrc>/landscape/data",
           "export": {"rev": ..., "dir": ..., "generator": [..]}, "export_names": {"BRAKE-1": "R-BRAKE-1", ..}}:
           every <data>/<name>_meta.json is rendered to OUTDIR/<name>.pdf by the renderer (matplotlib, TeX Gyre
           Termes from MiKTeX via kpsewhich; a PDF without Termes, or with DejaVu, fails). Grid and points come from
           the stamped export <dir>/<export name>.csv and _points.csv when it exists at rev (point names mapped to
           the renderer's), and the max difference to a committed stand-in is reported; otherwise from the committed
           stand-in <data>/<name>.csv and _points.csv, reported as such and marked STAND-IN in the PDF metadata.
           An export without a meta file is reported, not rendered.
  figsrc:  every *.tex with a documentclass there is built to OUTDIR/<name>.pdf; a figure reading a data file the
           pipeline does not emit fails.
"""
import argparse, csv, io, json, math, os, re, shutil, statistics, subprocess, sys, tempfile

STAMP_RE = re.compile(r'^#\s*provenance\s+analysis=(?P<a>[0-9a-f]{7,40})(?P<dirty>\s*\(DIRTY WORKING TREE\))?'
                      r'.*?\bcore=(?P<core>\S*)(?:.*?\bpin_ok=(?P<pin>[01]))?')
GEN_RE = re.compile(r'\bgenerator=(\S+)')     # optional: the script that wrote the file (derived outputs)
ROW_RE = re.compile(r'^(?P<sha>[0-9a-f]{7,40})(?P<dirty>\+dirty)?$')
ROW_COL = 'code_commit'


class Fail(Exception):
    pass


def git(root, *args):
    r = subprocess.run(['git', '-C', root, *args], capture_output=True, text=True, encoding='utf-8', errors='replace')
    return r.returncode, r.stdout.strip() if r.returncode == 0 else r.stdout


# ------------------------------------------------------------------ sources
class Source:
    """One output file: its text, a label for messages, and the revision it was read from (if any)."""

    def __init__(self, root, file, rev=None):
        self.file, self.rev, self.revsha = file, rev, None
        self.label = f'{rev}:{file}' if rev else file
        self.ext = os.path.splitext(file)[1].lower()
        if rev:
            rc, sha = git(root, 'rev-parse', '--verify', '--quiet', rev + '^{commit}')
            if rc != 0:
                raise Fail(f'{self.label}: revision {rev} is unknown to this repository')
            self.revsha = sha[:12]
            r = subprocess.run(['git', '-C', root, 'show', f'{sha}:{file}'], capture_output=True)
            if r.returncode != 0:
                raise Fail(f'{self.label}: output does not exist at {rev} ({self.revsha})')
            self.text = r.stdout.decode('utf-8')
        else:
            path = os.path.join(root, file)
            if not os.path.exists(path):
                raise Fail(f'{self.label}: output does not exist')
            self.text = open(path, encoding='utf-8').read()

    def json(self):
        return json.loads(self.text)

    def rows(self):
        lines = [l for l in self.text.splitlines(True) if not l.startswith('#')]
        if self.ext == '.jsonl':
            return [json.loads(l) for l in lines if l.strip()]
        return list(csv.DictReader(io.StringIO(''.join(lines)), delimiter='\t' if self.ext == '.tsv' else ','))


# ------------------------------------------------------------------ stamps
def parse_header_line(line, label):
    m = STAMP_RE.match(line.strip())
    if not m:
        raise Fail(f'{label}: unparseable provenance stamp: {line.strip()[:120]}')
    pin = m.group('pin')
    g = GEN_RE.search(line)
    return {'analysis': m.group('a'), 'dirty': bool(m.group('dirty')), 'core': m.group('core'),
            'pin_ok': None if pin is None else pin == '1', 'generator': g.group(1) if g else None,
            'line': line.strip()}


def header_stamp(src):
    """Header stamp (form H) or None."""
    if src.ext == '.json':
        doc = src.json()
        p = doc.get('provenance') if isinstance(doc, dict) else None
        if isinstance(p, str):
            return parse_header_line(p if p.lstrip().startswith('#') else '# provenance ' + p, src.label)
        if isinstance(p, dict) and p.get('analysis_commit'):
            return {'analysis': p['analysis_commit'], 'dirty': bool(p.get('analysis_dirty')),
                    'core': p.get('core_commit', ''), 'pin_ok': p.get('pin_ok'), 'generator': p.get('generator'),
                    'line': json.dumps(p)}
        return None
    # CSV / TSV / TXT and JSONL alike: the header line is one of the leading '#' lines. For JSONL these
    # lines precede the first JSON row, and Source.rows() skips them.
    for line in src.text.splitlines()[:20]:
        if not line.startswith('#'):
            return None
        if line.startswith('# provenance'):
            return parse_header_line(line, src.label)
    return None


def check_commit(root, label, sha, generators):
    """The commit is known and every generator exists in it. Returns the 12-char sha."""
    rc, full = git(root, 'rev-parse', '--verify', '--quiet', sha + '^{commit}')
    if rc != 0:
        raise Fail(f'{label}: stamped commit {sha} is unknown to this repository')
    for g in generators:
        rc, _ = git(root, 'cat-file', '-e', f'{full}:{g}')
        if rc != 0:
            raise Fail(f'{label}: generator {g} does not exist in the stamped commit {sha} (not committed)')
    return full[:12]


def check_header(root, label, st, generators):
    if st['dirty']:
        raise Fail(f"{label}: header stamp says DIRTY WORKING TREE (analysis={st['analysis']}); code that ran is not a commit")
    if st['pin_ok'] is False:
        raise Fail(f"{label}: header stamp says pin_ok=0 (core {st['core']} is not the declared pin)")
    if st.get('generator') and st['generator'] not in generators:
        raise Fail(f"{label}: header stamp names generator={st['generator']}, which is not among the spec's "
                   f"generators {generators}")
    return check_commit(root, label, st['analysis'], generators)


def check_rows(root, label, rows, generators):
    """Per-row stamps (form R) of the supplying rows. Returns the sorted distinct 12-char shas."""
    if not rows:
        raise Fail(f'{label}: no rows to carry a per-row stamp')
    shas = set()
    for i, r in enumerate(rows):
        v = r.get(ROW_COL)
        v = '' if v is None else str(v).strip()
        if not v:
            raise Fail(f'{label}: a supplying row has an empty {ROW_COL} (row {i + 1} of the supplying rows)')
        m = ROW_RE.match(v)
        if not m:
            raise Fail(f'{label}: unparseable {ROW_COL} {v!r}')
        if m.group('dirty'):
            raise Fail(f'{label}: a supplying row is stamped {v} (+dirty: the tree differed from the commit)')
        shas.add(m.group('sha'))
    return sorted(check_commit(root, label, s, generators) for s in shas)


def generators_of(e, what, key='generator'):
    gens = e.get(key)
    gens = [gens] if isinstance(gens, str) else list(gens or [])
    if not gens and key == 'generator':
        raise Fail(f'{what}: spec names no generator')
    return gens


def row_generators_of(e, what):
    """Generators checked at per-row (form R) commits: `row_generator` if the spec names it (a derived table whose
    rows carry the upstream run's commits), else `generator`."""
    return generators_of(e, what, 'row_generator') or generators_of(e, what)


def stamped_table(root, spec_src, what):
    """A whole-table source (figures): header-stamped, or every row stamped. -> (Source, rows, stamp text)."""
    gens = generators_of(spec_src, what)
    rgens = row_generators_of(spec_src, what)
    src = Source(root, spec_src['file'], spec_src.get('rev'))
    if spec_src.get('at_least'):
        if not src.rev:
            raise Fail(f'{src.label}: at_least needs rev')
        rc, _ = git(root, 'merge-base', '--is-ancestor', spec_src['at_least'], src.revsha)
        if rc != 0:
            raise Fail(f"{src.label}: read at {src.revsha}, which does not contain {spec_src['at_least']}")
    rows = src.rows()
    parts = []
    hdr = header_stamp(src)
    if hdr:
        parts.append(f"header analysis={check_header(root, src.label, hdr, gens)} core={hdr['core']}")
    if rows and ROW_COL in rows[0]:
        parts.append('code_commit=' + ','.join(check_rows(root, src.label, rows, rgens)) + ' rows by ' + ', '.join(rgens))
    if not parts:
        raise Fail(f'{src.label}: no provenance stamp (no "# provenance analysis=..." header line, no {ROW_COL} column)')
    at = f' @ {src.rev}={src.revsha}' if src.rev else ''
    return src, rows, f"{src.label}{at} : stamp {'; '.join(parts)} : generator {', '.join(gens)}"


# ------------------------------------------------------------------ numbers
def json_get(doc, dotted):
    cur = doc
    for part in re.findall(r'[^.\[\]]+|\[\d+\]', dotted):
        cur = cur[int(part[1:-1])] if part.startswith('[') else cur[part]
    return cur


def to_float(v, where):
    try:
        x = float(v)
    except (TypeError, ValueError):
        raise Fail(f'{where}: value {v!r} is not numeric')
    if math.isnan(x):
        raise Fail(f'{where}: value is NaN')
    return x


def evaluate(root, e):
    gens = generators_of(e, e['macro'])
    rgens = row_generators_of(e, e['macro'])
    src = Source(root, e['file'], e.get('rev'))
    label = src.label
    hdr = header_stamp(src)
    agg = e.get('agg', 'value')
    stamp_parts = []
    if hdr:
        stamp_parts.append(f"header analysis={check_header(root, label, hdr, gens)} core={hdr['core']}")

    if src.ext == '.json':
        if agg != 'value':
            raise Fail(f"{e['macro']}: agg {agg!r} is only defined for tabular outputs")
        doc = src.json()
        if isinstance(doc, dict) and ROW_COL in doc:
            stamp_parts.append('code_commit=' + ','.join(check_rows(root, label, [doc], rgens)))
        if not stamp_parts:
            raise Fail(f'{label}: no provenance stamp (neither "provenance" nor "{ROW_COL}" at the top level)')
        try:
            v = json_get(doc, e['column'])
        except (KeyError, IndexError, TypeError):
            raise Fail(f"{label}: JSON path {e['column']!r} not found")
        rowdesc, x = f"path {e['column']}", to_float(v, e['macro'])
    else:
        rows = src.rows()
        where, where_re = e.get('where', {}), e.get('where_re', {})
        group, all_where = e.get('group', []), e.get('all_where', {})
        needs_col = agg not in ('count', 'groups')
        if agg == 'groups' and not group:
            raise Fail(f"{e['macro']}: agg 'groups' needs 'group' columns")
        for col in list(where) + list(where_re) + list(group) + list(all_where) + ([e['column']] if needs_col else []):
            if rows and col not in rows[0]:
                raise Fail(f'{label}: no column {col!r}')
        sel = [r for r in rows if all(str(r.get(k)) == str(v) for k, v in where.items())
               and all(re.search(p, str(r.get(k))) for k, p in where_re.items())]
        rowdesc = 'rows ' + (', '.join([f'{k}={v}' for k, v in where.items()]
                                       + [f'{k}~/{p}/' for k, p in where_re.items()]) or 'all')
        if agg == 'groups':
            rowdesc += f" : groups by {','.join(group)}" + (
                ' with every row ' + ', '.join(f'{k}={v}' for k, v in all_where.items()) if all_where else '')
        if agg not in ('count', 'groups') and not sel:
            raise Fail(f'{label}: {rowdesc} matches no row')
        if agg == 'value' and len(sel) != 1:
            raise Fail(f'{label}: {rowdesc} matches {len(sel)} rows, expected exactly 1')
        if rows and ROW_COL in rows[0]:
            supplying = sel if sel else rows
            stamp_parts.append(f'code_commit={",".join(check_rows(root, label, supplying, rgens))} '
                               f'({len(supplying)} supplying rows)')
        if not stamp_parts:
            raise Fail(f'{label}: no provenance stamp (no "# provenance analysis=..." header line, no {ROW_COL} column)')
        if agg == 'count':
            x = len(sel)
        elif agg == 'groups':      # distinct groups of the selected rows; with all_where, only groups all of whose rows match
            groups = {}
            for r in sel:
                groups.setdefault(tuple(str(r.get(c)) for c in group), []).append(r)
            x = sum(1 for g in groups.values()
                    if all(str(r.get(k)) == str(v) for r in g for k, v in all_where.items()))
        elif agg == 'value':
            x = to_float(sel[0][e['column']], e['macro'])
        else:
            vals = [to_float(r[e['column']], e['macro']) for r in sel]
            x = {'sum': sum, 'min': min, 'max': max}[agg](vals)
    fmt = e.get('format', '{:d}' if agg in ('count', 'groups') else '{:.6g}')
    text = fmt.format(int(x) if fmt.endswith('d}') else x)
    at = f' @ {src.rev}={src.revsha}' if src.rev else ''
    comment = (f"{label}{at} : column {e.get('column', '-')} : {rowdesc} : agg {agg} : "
               f"stamp {'; '.join(stamp_parts)} : generator {', '.join(gens)}")
    return text, comment


# ------------------------------------------------------------------ figures
def _need(r, col, what):
    if col not in r:
        raise Fail(f'{what}: source has no column {col!r}')
    return r[col]


def _num(r, col, what):
    v = _need(r, col, what)
    try:
        x = float(v)
    except (TypeError, ValueError):
        raise Fail(f'{what}: {col} = {v!r} is not numeric (no placeholder is written)')
    if math.isnan(x):
        raise Fail(f'{what}: {col} is NaN (no placeholder is written)')
    return x


def multi_source_corpus(rows, what):
    base = [r for r in rows if _need(r, 'corpus', what) == 'corpus_v2.1' and _need(r, 'single_source', what) == '0']
    if not base:
        raise Fail(f'{what}: no multi-source corpus pairs in the source')
    return base


def pair_name(rule):
    return rule[2:] if rule.startswith('R-') else rule


def percentile(xs, q):
    """numpy.percentile's default ('linear', type 7): position q/100*(n-1), linear interpolation."""
    s = sorted(xs)
    if not s:
        raise Fail('percentile of an empty set')
    h = (len(s) - 1) * q / 100.0
    lo = math.floor(h)
    hi = min(lo + 1, len(s) - 1)
    return s[lo] + (h - lo) * (s[hi] - s[lo])


ARM1 = [('impact', 'impact_analysis_uniform'), ('causa', 'causa'), ('affine', 'affine'), ('band', 'largest_band')]
RQ1_SINGLE_ORDER = [('causa', 'CAUSA'), ('affine', 'affine'), ('impact', 'impact'), ('band', 'band')]


def arm1_rows(rows, what):
    """Single-source arm: one record per multi-source corpus pair (expected share of the excess removed);
    band is None where largest band is inapplicable (zero nominal value)."""
    out = []
    for r in multi_source_corpus(rows, what):
        w = f"{what} {r['rule']}"
        d = {'pair': pair_name(r['rule'])}
        for col, s in ARM1:
            res = _need(r, s + '_resolved', w)
            if col == 'band' and res.startswith('inapplicable'):
                d[col], d[col + '_resolved'] = None, None
            else:
                d[col], d[col + '_resolved'] = _num(r, s + '_share', w), _num(r, s + '_resolved', w)
        out.append(d)
    return out


def nan_or(v):
    return 'nan' if v is None else v


def build_rq1_pairs(rows, what):
    """figsrc/data/rq1_pairs.csv: y pair impact causa affine band, ascending by causa, y = 1..n."""
    recs = sorted(arm1_rows(rows, what), key=lambda d: (d['causa'], d['pair']))
    out = [{'y': i, 'pair': d['pair'], **{c: nan_or(d[c]) for c, _ in ARM1}} for i, d in enumerate(recs, 1)]
    return ['y', 'pair', 'impact', 'causa', 'affine', 'band'], out, {}


def build_rq1_single(rows, what):
    """figsrc/data/rq1_single.csv: strategy median q1 q3 pairs (numpy default percentiles; band over its
    applicable pairs only), plus the single-source-arm macros."""
    recs = arm1_rows(rows, what)
    out, med = [], {}
    for col, label in RQ1_SINGLE_ORDER:        # labels and order = rq1_single.tex's symbolic x coords
        xs = [d[col] for d in recs if d[col] is not None]
        med[col] = percentile(xs, 50)
        out.append({'strategy': label, 'median': med[col], 'q1': percentile(xs, 25), 'q3': percentile(xs, 75),
                    'pairs': len(xs)})
    res = {col: sum(d[col + '_resolved'] for d in recs if d[col + '_resolved'] is not None) for col, _ in ARM1}
    macros = {
        'rqOnePairs': (str(len(recs)), 'multi-source corpus pairs in the single-source arm'),
        'rqOneMedianCausa': ('{:.2f}'.format(med['causa']), 'median CAUSA expected share of the excess removed'),
        'rqOneMedianImpact': ('{:.2f}'.format(med['impact']), 'median impact-analysis expected share of the excess removed'),
        'rqOneMedianBand': ('{:.2f}'.format(med['band']), 'median largest-band expected share (applicable pairs only)'),
        'rqOneResolvedCausa': ('{:g}'.format(round(res['causa'], 2)), 'pairs resolved by the CAUSA single-source repair (expected over ties)'),
        'rqOneResolvedImpact': ('{:g}'.format(round(res['impact'], 2)), 'pairs resolved by the impact-analysis repair (expected over ties)'),
    }
    return ['strategy', 'median', 'q1', 'q3', 'pairs'], out, macros


JOINT = [('causa', 'CAUSA', 'causa_joint'), ('coefficient', 'coefficient', 'coef_joint'),
         ('greedy', 'greedy', 'greedy_largest_band'), ('tightenall', 'tighten-all', 'tighten_all')]
DECIDED = ('ok', 'non_monotone')                              # p3_summary.py's decided statuses


def build_rq2_pairs(rows, what):
    """figsrc/data/rq2_pairs.csv: y pair causa coefficient greedy tightenall (total tightening; nan where the
    strategy is undecided), ascending by causa with undecided CAUSA rows last, y = 1..n."""
    recs = []
    for r in multi_source_corpus(rows, what):
        w = f"{what} {r['rule']}"
        d = {'pair': pair_name(r['rule'])}
        for col, _, s in JOINT:
            d[col] = _num(r, s + '_cut', w) if _need(r, s + '_status', w) in DECIDED else None
        recs.append(d)
    recs.sort(key=lambda d: (d['causa'] is None, d['causa'] if d['causa'] is not None else 0, d['pair']))
    out = [{'y': i, 'pair': d['pair'], **{c: nan_or(d[c]) for c, _, _ in JOINT}} for i, d in enumerate(recs, 1)]
    return ['y', 'pair'] + [c for c, _, _ in JOINT], out, {}


def build_rq2_joint(rows, what):
    """figsrc/data/rq2_joint.csv: strategy tightening sources over the common decided set (multi-source corpus
    pairs decided by all four strategies), plus the joint-arm macros."""
    base = multi_source_corpus(rows, what)
    common = [r for r in base if all(_need(r, s + '_status', what) in DECIDED for _, _, s in JOINT)]
    if not common:
        raise Fail(f'{what}: the common decided set is empty')
    out, tot = [], {}
    for _, label, s in JOINT:
        t = sum(_num(r, s + '_cut', f"{what} {r['rule']}") for r in common)
        n = sum(_num(r, s + '_revised', f"{what} {r['rule']}") for r in common)
        if n != int(n):
            raise Fail(f'{what}: {s}_revised does not sum to an integer ({n})')
        tot[label] = (t, int(n))
        out.append({'strategy': label, 'tightening': t, 'sources': int(n)})
    bad = [r['rule'] for r in common if _need(r, 'exhaustive_status', what) != 'ok']
    if bad:
        raise Fail(f'{what}: exhaustive undecided for {bad}; no exhaustive source count is written')
    exh = sum(_num(r, 'exhaustive_size', f"{what} {r['rule']}") for r in common)
    macros = {
        'rqTwoPairs': (str(len(common)), 'multi-source corpus pairs decided by all four joint strategies'),
        'rqTwoTightenCausa': ('{:.1f}'.format(tot['CAUSA'][0]), 'total tightening, CAUSA joint'),
        'rqTwoTightenCoeff': ('{:.1f}'.format(tot['coefficient'][0]), 'total tightening, coefficient joint'),
        'rqTwoTightenGreedy': ('{:.1f}'.format(tot['greedy'][0]), 'total tightening, greedy largest band'),
        'rqTwoTightenAll': ('{:.1f}'.format(tot['tighten-all'][0]), 'total tightening, tighten-all'),
        'rqTwoSourcesCausa': (str(tot['CAUSA'][1]), 'sources revised, CAUSA joint'),
        'rqTwoSourcesExhaustive': (str(int(exh)), 'minimum sources (exhaustive), summed over the common set'),
    }
    return ['strategy', 'tightening', 'sources'], out, macros


REL = [('coefficient', 'coef_joint'), ('greedy', 'greedy_largest_band'), ('tightenall', 'tighten_all')]


def build_rq2_rel(rows, what):
    """figsrc/data/rq2_rel.csv: y pair coefficient greedy tightenall exhaustive, each = that strategy's total
    tightening / CAUSA-joint's (causa_joint_tightening), full precision; exhaustive = the minimum subset size
    (each removed source counts 1). nan where the strategy or CAUSA-joint is undecided or inapplicable.
    Rows in rq1_pairs order (ascending CAUSA single-source share), y = 1..n. Data findings: every ratio below 1."""
    order = [d['pair'] for d in sorted(arm1_rows(rows, what), key=lambda d: (d['causa'], d['pair']))]
    by = {pair_name(r['rule']): r for r in multi_source_corpus(rows, what)}
    out, notes = [], []
    for i, pair in enumerate(order, 1):
        r, w = by[pair], f'{what} {pair}'
        den = (_num(r, 'causa_joint_tightening', w)
               if _need(r, 'causa_joint_tightening_status', w) in DECIDED else None)
        num = {col: _num(r, s + '_cut', w) if _need(r, s + '_status', w) in DECIDED else None for col, s in REL}
        if _need(r, 'exhaustive_search_status', w) == 'ok':
            k = _num(r, 'exhaustive_min_size', w)
            if _num(r, 'exhaustive_tightening', w) != k:
                raise Fail(f'{w}: exhaustive_tightening differs from exhaustive_min_size')
            num['exhaustive'] = k
        else:
            num['exhaustive'] = None
        d = {'y': i, 'pair': pair}
        for col, v in num.items():
            d[col] = 'nan' if v is None or den is None else v / den
            if d[col] != 'nan' and d[col] < 1:
                notes.append(f'rq2_rel {pair}: {col} / CAUSA-joint = {d[col]!r} < 1')
        out.append(d)
    return ['y', 'pair', 'coefficient', 'greedy', 'tightenall', 'exhaustive'], out, {}, notes


BUILDERS = {'rq1_pairs': build_rq1_pairs, 'rq1_single': build_rq1_single,
            'rq2_pairs': build_rq2_pairs, 'rq2_joint': build_rq2_joint, 'rq2_rel': build_rq2_rel}


NODE_RE = re.compile(r'\\node\[[^\]]*\]\s*at\s*\(axis cs:\s*[^,]+,\s*([-0-9.]+)\s*\)\s*\{(.*)\};')


def check_rows_alike(name, text, other_name, other_text):
    """Data findings: every pair whose row position (y) differs between two emitted data files."""
    a = {r['pair']: r['y'] for r in parse_data(text)[1]}
    b = {r['pair']: r['y'] for r in parse_data(other_text)[1]}
    return [f'{name} vs {other_name}: {p} at row {a.get(p, "-")} vs {b.get(p, "-")}'
            for p in sorted(set(a) | set(b)) if a.get(p) != b.get(p)]


ARROW_RE = re.compile(r'\\draw\[.*?\]\s*\(axis cs:\s*[^,()]+,\s*([-0-9.]+)\s*\)\s*--\s*'
                      r'\(axis cs:\s*[^,()]+,\s*([-0-9.]+)\s*\);')


def _not_one(v, tol):
    return v != 'nan' and abs(float(v) - 1) > tol


def check_annotation(root, figsrc, ann, emitted):
    """Data findings for one figure annotation; the annotation is never moved. Either the note sits at row `y`
    and states `pair`, or (`arrows`: [{"y", "pair"}, ..]) the note sits anywhere and arrows drawn from it end at
    those rows. At each stated row: the row must hold the pair, the `nan` columns must be nan, each `differ` pair
    of columns must differ, and each `not_one` column must be farther than `tol` from 1. With `complete`, every
    row meeting the `differ` / `not_one` criteria must be one the annotation points at."""
    fig, text = ann['figure'], ann['text']
    tex = open(os.path.join(root, figsrc, fig), encoding='utf-8').read()
    nodes = [float(ny) for ny, t in NODE_RE.findall(tex) if text in re.sub(r'\s*\\\\\s*', ' ', t)]
    where = f"{fig} '{text}'"
    if 'arrows' in ann:
        targets = [(a['y'], a['pair']) for a in ann['arrows']]
        ends = [float(e) for s, e in ARROW_RE.findall(tex) if any(abs(float(s) - ny) < 0.6 for ny in nodes)]
        if not nodes:
            return [f'{where}: no such annotation in the figure']
        f = [f'{where}: no arrow from the note ends at row {y} (arrows end at {ends})'
             for y, _ in targets if not any(abs(e - y) < 0.6 for e in ends)]
        f += [f'{where}: an arrow ends at {e}, which is not a stated row' for e in ends
              if not any(abs(e - y) < 0.6 for y, _ in targets)]
    else:
        targets = [(ann['y'], ann['pair'])]
        if not any(abs(ny - ann['y']) < 0.6 for ny in nodes):
            return [f"{where} row {ann['y']}: no such annotation in the figure (found at rows {nodes})"]
        f = []
    data = data_files_read(tex)
    if len(data) != 1 or data[0] not in emitted:
        return f + [f'{where}: figure reads {data}, not one emitted data file']
    rows = {int(r['y']): r for r in parse_data(emitted[data[0]][0])[1]}
    tol = ann.get('tol', 0)
    for y, pair in targets:
        r, w = rows.get(y), f'{where} row {y}'
        if r is None or r['pair'] != pair:
            at = [k for k, v in rows.items() if v['pair'] == pair]
            f.append(f"{w}: row {y} is {r['pair'] if r else 'missing'}, not {pair} ({pair} is at row {at})")
            continue
        f += [f'{w}: {pair} {c} = {r[c]}, not nan' for c in ann.get('nan', []) if r[c] != 'nan']
        f += [f'{w}: {pair} {a} = {b} = {r[a]}, not different' for a, b in ann.get('differ', []) if r[a] == r[b]]
        f += [f'{w}: {pair} {c} = {r[c]}, within {tol} of 1' for c in ann.get('not_one', []) if not _not_one(r[c], tol)]
    if ann.get('complete'):
        stated = {y for y, _ in targets}
        for y, r in sorted(rows.items()):
            hit = (any(r[a] != r[b] for a, b in ann.get('differ', []))
                   or any(_not_one(r[c], tol) for c in ann.get('not_one', [])))
            if hit and y not in stated:
                f.append(f"{where}: row {y} ({r['pair']}) meets the stated criterion but is not pointed at")
    return f


def fmt_cell(v):
    if isinstance(v, float):
        return repr(v)                                        # shortest round-trip: no precision lost
    return str(v)


def render_data(cols, rows):
    """Space-separated, header row; a value containing a space must be brace-grouped (pgfplotstable)."""
    lines = [' '.join(cols)]
    for d in rows:
        cells = [fmt_cell(d[c]) for c in cols]
        for c, cell in zip(cols, cells):
            if ' ' in cell and not (cell.startswith('{') and cell.endswith('}')):
                raise Fail(f'figure data: column {c} value {cell!r} contains a space and is not brace-grouped')
        lines.append(' '.join(cells))
    return '\n'.join(lines) + '\n'


TOKEN = re.compile(r'\{[^}]*\}|\S+')


def parse_data(text):
    lines = [l for l in text.splitlines() if l.strip()]
    head = lines[0].split()
    return head, [dict(zip(head, TOKEN.findall(l))) for l in lines[1:]]


def decimals(s):
    return len(s.split('.', 1)[1]) if '.' in s else 0


def at_ref_rounding(value_text, ref_text):
    """The emitted value rounded half-up to the reference's decimals, computed on its exact decimal text."""
    from decimal import Decimal, ROUND_HALF_UP
    q = Decimal(1).scaleb(-decimals(ref_text))
    return Decimal(value_text).quantize(q, rounding=ROUND_HALF_UP)


def compare_data(name, emitted_text, ref_text):
    """Findings: every difference between the emitted data and the reference. Rows are matched by their key
    (the first text column: pair / strategy); values are compared at the reference's own rounding; the row order
    is compared separately."""
    from decimal import Decimal
    f = []
    eh, er = parse_data(emitted_text)
    rh, rr = parse_data(ref_text)
    if eh != rh:
        return [f'{name}: columns differ: emitted {eh}, reference {rh}']
    key = next((c for c in eh if c not in ('y',)), eh[0])
    ek, rk = [r.get(key) for r in er], [r.get(key) for r in rr]
    if set(ek) != set(rk):
        f.append(f'{name}: rows differ: only emitted {sorted(set(ek) - set(rk))}, only in reference {sorted(set(rk) - set(ek))}')
    if ek != rk and set(ek) == set(rk):
        moved = [(k, i + 1, rk.index(k) + 1) for i, k in enumerate(ek) if rk.index(k) != i]
        f.append(f'{name}: row order differs (emitted position vs reference position): '
                 + ', '.join(f'{k} {a} vs {b}' for k, a, b in moved))
    R = {r.get(key): r for r in rr}
    for e in er:
        r = R.get(e.get(key))
        if r is None:
            continue
        for c in eh:
            if c in ('y', key):
                continue
            ev, rv = e.get(c, ''), r.get(c, '')
            if ev == rv or (ev == 'nan' and rv == 'nan'):
                continue
            try:
                Decimal(rv); float(ev)
                numeric = 'nan' not in (ev, rv)
            except Exception:
                numeric = False
            if numeric and at_ref_rounding(ev, rv) == Decimal(rv):
                continue
            shown = (' (= %s at the reference rounding, %d decimals)' % (at_ref_rounding(ev, rv), decimals(rv))
                     if numeric else '')
            f.append(f'{name} {e.get(key)}: {c} emitted {ev}{shown}, reference {rv}')
    return f


PDFLATEX_TIMEOUT = 180


def _is_miktex():
    try:
        return 'MiKTeX' in subprocess.run(['pdflatex', '--version'], capture_output=True, text=True, timeout=30).stdout
    except Exception:
        return False


MIKTEX = _is_miktex()


def pdf_escape(s):
    return s.replace('\\', '\\\\').replace('(', '\\(').replace(')', '\\)')


DATA_RE = re.compile(r'(?:pgfplotstableread|table)\s*(?:\[[^\]]*\])?\s*\{\s*([^}\s]+\.(?:csv|dat|tsv|txt))\s*\}')


def data_files_read(tex_text):
    """Data files a figure TeX reads (\\pgfplotstableread{..} / table{..}), as written in the TeX."""
    return sorted(set(DATA_RE.findall(tex_text)))


def build_pdfs(root, figsrc, emitted, outdir, tool):
    """Build every <figsrc>/*.tex with pdflatex in a temporary copy that holds the emitted data files.
    `emitted`: {path relative to figsrc: (data text, stamp)}. A figure reading a data file the pipeline did not
    emit fails (that file would be hand-typed). Each PDF's metadata records the stamps of the data it reads."""
    src = os.path.join(root, figsrc)
    texs = sorted(f for f in os.listdir(src) if f.endswith('.tex')) if os.path.isdir(src) else []
    if not texs:
        raise Fail(f'{figsrc}: no figure sources (*.tex)')
    tmp = tempfile.mkdtemp(prefix='mkfig_')
    built = []
    try:
        for fn in os.listdir(src):
            if fn.endswith('.tex'):
                shutil.copy(os.path.join(src, fn), tmp)
        for rel, (text, _) in emitted.items():
            p = os.path.join(tmp, rel)
            os.makedirs(os.path.dirname(p), exist_ok=True)
            open(p, 'w', encoding='utf-8', newline='\n').write(text)
        for fn in texs:
            text = open(os.path.join(src, fn), encoding='utf-8').read()
            if '\\documentclass' not in text:
                continue                                       # an included file such as common.tex
            job = fn[:-4]
            reads = data_files_read(text)
            foreign = [d for d in reads if os.path.normpath(d) not in {os.path.normpath(k) for k in emitted}]
            if foreign:
                raise Fail(f'{figsrc}/{fn}: reads data the pipeline does not emit: {foreign}')
            stamps = '; '.join(f'{d} <- {emitted[d][1]}' for d in reads) or 'no data files'
            info = ('\\pdfinfo{/Title (%s) /Subject (%s) /Keywords (%s)}'
                    % (pdf_escape(job), pdf_escape(stamps), pdf_escape(f'built by tools/make_numbers.py at {tool}')))
            cmd = ['pdflatex', '-interaction=nonstopmode', '-halt-on-error', f'-jobname={job}']
            if MIKTEX:
                cmd.insert(1, '--disable-installer')           # a missing package fails; it never opens a dialog
            try:
                r = subprocess.run(cmd + [info + f'\\input{{{fn}}}'], cwd=tmp, capture_output=True, text=True,
                                   encoding='utf-8', errors='replace', timeout=PDFLATEX_TIMEOUT)
            except subprocess.TimeoutExpired:
                raise Fail(f'{figsrc}/{fn}: pdflatex did not finish within {PDFLATEX_TIMEOUT} s')
            pdf = os.path.join(tmp, job + '.pdf')
            if r.returncode != 0 or not os.path.exists(pdf):
                missing = re.findall(r"File `([^']+)' not found", r.stdout)
                if missing:
                    raise Fail(f"{figsrc}/{fn}: pdflatex: LaTeX file(s) not installed: {', '.join(sorted(set(missing)))}")
                tail = '\n'.join(r.stdout.splitlines()[-15:])
                raise Fail(f'{figsrc}/{fn}: pdflatex failed (exit {r.returncode})\n{tail}')
            built.append((job + '.pdf', pdf))
        os.makedirs(outdir, exist_ok=True)
        for name, pdf in built:                                # copy only once every figure has built
            shutil.copy(pdf, os.path.join(outdir, name))
        return [n for n, _ in built]
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


# ------------------------------------------------------------------ landscapes
LS_POINT = {'causa_joint': 'causa', 'coef_joint': 'coef', 'best_single_removal': 'best_single',
            'as_declared': 'declared'}                         # p3_landscape.py point names -> renderer names
TERMES = 'texgyretermes-regular.otf'
LANDSCAPE_TIMEOUT = 300
LS_WRAPPER = r"""import glob, os, runpy, sys
fontdir, name, subject, keywords = sys.argv[1:5]
import matplotlib
matplotlib.use('Agg')
from matplotlib import font_manager
from matplotlib.figure import Figure
for f in glob.glob(os.path.join(fontdir, 'texgyretermes-*.otf')):
    font_manager.fontManager.addfont(f)
_save = Figure.savefig
def save(self, fname, *a, **kw):
    if str(fname).endswith('.pdf'):
        kw['metadata'] = {'Title': name, 'Subject': subject, 'Keywords': keywords, 'CreationDate': None}
    return _save(self, fname, *a, **kw)
Figure.savefig = save
sys.argv = ['render_landscape.py', name]
runpy.run_path('render_landscape.py', run_name='__main__')
"""


def _exists_at(root, rev, file):
    return subprocess.run(['git', '-C', root, 'cat-file', '-e', f'{rev}:{file}'], capture_output=True).returncode == 0


def _ls_grid(text):
    lines = [l.split() for l in text.splitlines() if l.strip()]
    h = lines[0]
    return {(round(float(r[h.index('k1')]), 9), round(float(r[h.index('k2')]), 9)):
            (float(r[h.index('r_hat')]), float(r[h.index('r_coef')])) for r in lines[1:]}


def landscape_diff(name, standin, export):
    """Data finding: the largest |difference| between a stand-in grid and the Phase 2 export (r_hat, r_coef)."""
    a, b = _ls_grid(standin), _ls_grid(export)
    common = set(a) & set(b)
    if not common:
        return f'landscape {name}: the stand-in and the export share no grid point'
    d = max(abs(x - y) for k in common for x, y in zip(a[k], b[k]))
    extra = '' if set(a) == set(b) else f'; grid points only in stand-in {len(set(a) - set(b))}, only in export {len(set(b) - set(a))}'
    return f'landscape {name}: max |export - stand-in| over r_hat, r_coef at {len(common)} grid points = {d!r}{extra}'


def _ls_point(r, what):
    """A point's renderer name: the `name` column (renderer format), or p3_landscape.py's `point` mapped."""
    if 'name' in r:
        return r['name']
    return LS_POINT.get(_need(r, 'point', f'landscape {what}'), r['point'])


def landscape_points_diff(name, standin, export):
    """Data finding: per point name, the largest |difference| in (k1, k2) between stand-in and export."""
    def pts(text):
        rows = [l.split() for l in text.splitlines() if l.strip()]
        return {r[0]: (float(r[1]), float(r[2])) for r in rows[1:]}
    a, b = pts(standin), pts(export)
    common = sorted(set(a) & set(b))
    d = {n: max(abs(x - y) for x, y in zip(a[n], b[n])) for n in common}
    worst = max(d, key=d.get) if d else None
    extra = '' if set(a) == set(b) else f'; only in stand-in {sorted(set(a) - set(b))}, only in export {sorted(set(b) - set(a))}'
    return (f'landscape {name}: points, max |export - stand-in| = {d[worst]!r} ({worst}) over {len(common)} points'
            if d else f'landscape {name}: points, no common point name') + extra


def landscape_inputs(root, ls):
    """Every name with <data>/<name>_meta.json -> (name, grid, points, meta, stamp), and data findings.
    Grid and points come from the stamped Phase 2 export when it exists at the spec's rev (converted to the
    renderer's format, nothing else changed), else from the committed stand-in, which is reported."""
    ddir = os.path.join(root, ls['data'])
    exp, emap = ls.get('export') or {}, ls.get('export_names', {})
    metas = sorted(fn[:-len('_meta.json')] for fn in os.listdir(ddir) if fn.endswith('_meta.json')) \
        if os.path.isdir(ddir) else []
    out, notes = [], []
    for name, ename in emap.items():
        if name not in metas and exp and _exists_at(root, exp['rev'], f"{exp['dir']}/{ename}.csv"):
            notes.append(f"landscape {name}: Phase 2 export {exp['dir']}/{ename}.csv exists, but there is no "
                         f"{ls['data']}/{name}_meta.json; not rendered")
    for name in metas:
        meta = open(os.path.join(ddir, name + '_meta.json'), encoding='utf-8').read()
        json.loads(meta)
        ename = emap.get(name, name)
        gfile, pfile = f"{exp.get('dir')}/{ename}.csv", f"{exp.get('dir')}/{ename}_points.csv"
        if exp and _exists_at(root, exp['rev'], gfile):
            src = {k: exp[k] for k in ('rev', 'generator', 'at_least') if k in exp}
            _, rg, sg = stamped_table(root, dict(src, file=gfile), f'landscape {name}')
            _, rp, sp = stamped_table(root, dict(src, file=pfile), f'landscape {name}')
            grid = 'k1 k2 r_hat r_coef\n' + ''.join(f"{_need(r, 'k1', name)} {r['k2']} {_need(r, 'r_hat', name)} "
                                                    f"{_need(r, 'r_coef', name)}\n" for r in rg)
            pts = 'name k1 k2\n' + ''.join(f"{_ls_point(r, name)} {r['k1']} {r['k2']}\n"
                                           for r in rp if r.get('on_slice', '1') == '1')
            stamp = f'{sg}; points {sp}'
            sfile = os.path.join(ddir, name + '.csv')
            if os.path.exists(sfile):
                notes.append(landscape_diff(name, open(sfile, encoding='utf-8').read(), grid))
            spts = os.path.join(ddir, name + '_points.csv')
            if os.path.exists(spts):
                notes.append(landscape_points_diff(name, open(spts, encoding='utf-8').read(), pts))
        else:
            paths = [os.path.join(ddir, name + x) for x in ('.csv', '_points.csv')]
            missing = [x for x in paths if not os.path.exists(x)]
            if missing:
                raise Fail(f'landscape {name}: no Phase 2 export ({gfile}) and no stand-in {missing}')
            grid, pts = (open(x, encoding='utf-8').read() for x in paths)
            stamp = (f"STAND-IN, not a Phase 2 output: {ls['data']}/{name}.csv, {name}_points.csv "
                     f"(no export {exp.get('rev')}:{gfile})")
            notes.append(f'landscape {name}: rendered from the stand-in (unstamped); no Phase 2 export '
                         f"{exp.get('rev')}:{gfile}")
        out.append((name, grid, pts, meta, stamp))
    return out, notes


def render_landscapes(root, ls, inputs, staging, tool):
    """Render each landscape with the spec's renderer (unchanged) in a temporary directory; the PDF carries the
    stamp in its metadata and must embed TeX Gyre Termes (no silent font fallback). -> PDF names in staging."""
    r = subprocess.run(['kpsewhich', TERMES], capture_output=True, text=True)
    font = r.stdout.strip()
    if r.returncode != 0 or not font or not os.path.exists(font):
        raise Fail(f'landscapes: TeX Gyre Termes ({TERMES}) not found; no fallback font is used')
    tmp = tempfile.mkdtemp(prefix='mkls_')
    names = []
    try:
        shutil.copy(os.path.join(root, ls['renderer']), os.path.join(tmp, 'render_landscape.py'))
        open(os.path.join(tmp, '_mk_wrapper.py'), 'w', encoding='utf-8').write(LS_WRAPPER)
        os.makedirs(os.path.join(tmp, 'data'))
        for name, grid, pts, meta, stamp in inputs:
            for suffix, text in (('.csv', grid), ('_points.csv', pts), ('_meta.json', meta)):
                open(os.path.join(tmp, 'data', name + suffix), 'w', encoding='utf-8', newline='\n').write(text)
            try:
                rr = subprocess.run([sys.executable, '_mk_wrapper.py', os.path.dirname(font), name,
                                     f"data/{name}.csv <- {stamp}", f'built by tools/make_numbers.py at {tool}'],
                                    cwd=tmp, capture_output=True, text=True, encoding='utf-8', errors='replace',
                                    timeout=LANDSCAPE_TIMEOUT)
            except subprocess.TimeoutExpired:
                raise Fail(f'landscape {name}: renderer did not finish within {LANDSCAPE_TIMEOUT} s')
            pdf = os.path.join(tmp, name + '.pdf')
            if rr.returncode != 0 or not os.path.exists(pdf):
                raise Fail(f'landscape {name}: renderer failed (exit {rr.returncode})\n' + rr.stderr[-1500:])
            raw = open(pdf, 'rb').read()
            if b'TeXGyreTermes' not in raw or b'DejaVu' in raw:
                raise Fail(f'landscape {name}: the PDF does not use TeX Gyre Termes only '
                           f"(Termes {b'TeXGyreTermes' in raw}, DejaVu {b'DejaVu' in raw})")
            shutil.copy(pdf, os.path.join(staging, name + '.pdf'))
            names.append(name + '.pdf')
        return names
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


# ------------------------------------------------------------------ main
def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('spec')
    ap.add_argument('--outdir', default='paper/icsa2027/generated')
    ap.add_argument('--root', default='.')
    ap.add_argument('--check', action='store_true')
    a = ap.parse_args(argv)
    root = os.path.abspath(a.root)
    spec = json.load(open(a.spec, encoding='utf-8'))
    entries, datasets, figsrc = spec.get('numbers', []), spec.get('datasets', []), spec.get('figsrc')
    outdir = os.path.join(root, a.outdir)
    seen, out, fails, findings, emitted = set(), [], [], [], {}
    data_findings, by_name = [], {}

    def add_macro(m, text, claim, comment):
        if not re.fullmatch(r'[A-Za-z]+', m):
            raise Fail(f'macro name {m!r} is not letters only')
        if m in seen:
            raise Fail(f'macro {m} defined twice')
        seen.add(m)
        out.append(f"% {claim}\n% {comment}\n\\newcommand{{\\{m}}}{{{text}}}")

    for e in entries:
        m = e.get('macro', '')
        try:
            text, comment = evaluate(root, e)
            add_macro(m, text, e.get('claim', ''), comment)
        except Fail as f:
            fails.append(f'{m}: {f}')
    for ds in datasets:
        name = ds.get('name', '?')
        try:
            if ds.get('builder') not in BUILDERS:
                raise Fail(f"unknown builder {ds.get('builder')!r}")
            src, rows, stamp = stamped_table(root, ds['source'], name)
            res = BUILDERS[ds['builder']](rows, f'{name} ({src.label})')
            cols, data, macros = res[:3]
            data_findings += res[3] if len(res) > 3 else []
            text = render_data(cols, data)
            by_name[name] = (ds['data'], text)
            for m, (val, claim) in macros.items():
                add_macro(m, val, claim, f'dataset {name} : {stamp}')
            rel = os.path.relpath(os.path.join(root, ds['data']), os.path.join(root, figsrc)) if figsrc else ds['data']
            emitted[rel.replace(os.sep, '/')] = (text, stamp)
            if a.check:            # the reference is the COMMITTED data file (HEAD), never the working-tree copy
                r = subprocess.run(['git', '-C', root, 'show', f"HEAD:{ds['data']}"], capture_output=True)
                if r.returncode == 0:
                    findings += compare_data(ds['data'] + ' (committed)', text, r.stdout.decode('utf-8'))
                else:
                    findings.append(f"{ds['data']}: no committed reference to compare with")
        except Fail as f:
            fails.append(f'{name}: {f}')
    for ds in datasets:            # rows the paper lists identically across figures
        o = ds.get('same_rows_as')
        if o and ds.get('name') in by_name and o in by_name:
            data_findings += check_rows_alike(*by_name[ds['name']], *by_name[o])
    for ann in spec.get('annotations', []):
        try:
            data_findings += check_annotation(root, figsrc, ann, emitted)
        except (KeyError, OSError, ValueError) as ex:
            fails.append(f'annotation {ann}: {ex!r}')
    ls, ls_inputs = spec.get('landscapes'), []
    if ls:
        try:
            ls_inputs, notes = landscape_inputs(root, ls)
            data_findings += notes
        except (Fail, OSError, ValueError, KeyError) as ex:
            fails.append(f'landscapes: {ex}')
    for f in fails:
        print('FAIL', f, file=sys.stderr)
    for f in findings:
        print('FINDING', f)
    for f in data_findings:        # facts about the emitted data; reported, never a failure, no exit-code effect
        print('FINDING (data)', f)
    n = len(entries) + len(datasets)
    pdf_names = ([fn[:-4] + '.pdf' for fn in os.listdir(os.path.join(root, figsrc)) if fn.endswith('.tex')]
                 if figsrc and os.path.isdir(os.path.join(root, figsrc)) else [])
    if ls and os.path.isdir(os.path.join(root, ls['data'])):
        pdf_names += [fn[:-len('_meta.json')] + '.pdf' for fn in os.listdir(os.path.join(root, ls['data']))
                      if fn.endswith('_meta.json')]

    def remove_stale(note):
        removed = []
        for fn in ['numbers.tex'] + pdf_names:
            p = os.path.join(outdir, fn)
            if os.path.exists(p):
                os.remove(p); removed.append(fn)
        print(f"{note}; nothing written" + (f"; stale {', '.join(removed)} removed" if removed else ''),
              file=sys.stderr)

    if a.check:
        print(f'{n} entries/datasets, {n - len(fails)} ok, {len(fails)} failed, {len(findings)} findings, '
              f'{len(data_findings)} data findings; nothing written (--check)', file=sys.stderr)
        return 1 if fails else (2 if findings else 0)
    if fails:
        remove_stale(f'{n} entries/datasets, {len(fails)} failed')
        return 1
    rc, tool = git(root, 'rev-parse', '--short=12', 'HEAD')
    # the build's own provenance: +dirty when this script or a figure source differs from that commit
    me = os.path.relpath(os.path.abspath(__file__), root).replace(os.sep, '/')
    watched = [me] + ([f"{figsrc}/{fn}" for fn in os.listdir(os.path.join(root, figsrc)) if fn.endswith('.tex')]
                      if figsrc else [])
    if ls:
        watched.append(os.path.dirname(ls['renderer']).replace(os.sep, '/'))   # renderer, stand-ins, metas
    rc2, st = git(root, 'status', '--porcelain', '--', *watched)
    if rc2 == 0 and st.strip():
        tool += '+dirty'
    staging = tempfile.mkdtemp(prefix='mkstage_')
    try:                           # every PDF first (from the emitted data, in temporary directories) ...
        ls_built = render_landscapes(root, ls, ls_inputs, staging, tool) if ls_inputs else []
        if figsrc:
            for name in build_pdfs(root, figsrc, emitted, outdir, tool):
                print('built', os.path.relpath(os.path.join(outdir, name), root))
        os.makedirs(outdir, exist_ok=True)
        for name in ls_built:
            shutil.copy(os.path.join(staging, name), os.path.join(outdir, name))
            print('built', os.path.relpath(os.path.join(outdir, name), root))
    except Fail as f:
        print('FAIL', f, file=sys.stderr)
        remove_stale('figure build failed')
        return 1
    finally:
        shutil.rmtree(staging, ignore_errors=True)
    for ds in datasets:            # ... then the data files, only once every figure has built
        dpath = os.path.join(root, ds['data'])
        rel = os.path.relpath(dpath, os.path.join(root, figsrc)).replace(os.sep, '/') if figsrc else ds['data']
        os.makedirs(os.path.dirname(dpath), exist_ok=True)
        open(dpath, 'w', encoding='utf-8', newline='\n').write(emitted[rel][0])
        print('wrote', ds['data'])
    os.makedirs(outdir, exist_ok=True)
    hdr = (f'% numbers.tex: generated by tools/make_numbers.py from {os.path.relpath(a.spec, root)} '
           f'at repository commit {tool}. Do not edit; re-run the script.\n')
    with open(os.path.join(outdir, 'numbers.tex'), 'w', encoding='utf-8', newline='\n') as fh:
        fh.write(hdr + '\n'.join(out) + '\n')
    print(f'wrote {os.path.relpath(os.path.join(outdir, "numbers.tex"), root)}: {len(out)} numbers')
    return 0


if __name__ == '__main__':
    sys.exit(main())
