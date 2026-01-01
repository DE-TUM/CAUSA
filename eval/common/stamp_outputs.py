"""Stamp batch outputs with their provenance (batch_v21; user rule 2026-10-01).

The stamp is EXACTLY the line mmscore.runProvenance writes, the format
tools/make_numbers.py (rule-audit b76127e) checks:
    # provenance analysis=<sha> core=<sha> declared=<sha> pin_ok=1 matlab=... at=...
It is produced by the stage's own MATLAB process (run_batch.sh writes it to
STAMP_FILE with mmscore.runProvenance(fid)); this script never composes one.

usage: stamp_outputs.py --out OUT --stage STAGE --since EPOCH --stamp-file FILE

- refuses (exit 2) a stamp line that is DIRTY, pin_ok=0, or not in that format
- every .csv / .tsv / .txt / .log under OUT modified since EPOCH (the shared catch
  log only at --stage final) gets the line prepended, unless one of its first 5
  header (its leading run of "#" lines, as make_numbers.py reads it) already holds
  a "# provenance" line; every text output is re-checked by that rule afterwards
- .json outputs must carry a top-level "provenance" (written by their producer);
  a JSON without one is reported in OUT/STAMP_FAILURES.txt and exits 3
- .mat outputs carry a `provenance` variable (run_batch.sh); here only recorded
- every file goes to OUT/MANIFEST.tsv (stage, path, bytes, sha256); --stage final
  also writes OUT/STRAY.txt: files the run changed outside OUT (git status)
"""
import argparse, hashlib, json, os, re, subprocess, sys

STAMP_RE = re.compile(r'^#\s*provenance\s+analysis=(?P<a>[0-9a-f]{7,40})(?P<dirty>\s*\(DIRTY WORKING TREE\))?'
                      r'.*?\bcore=(?P<core>\S*)(?:.*?\bpin_ok=(?P<pin>[01]))?')   # = make_numbers.py
ap = argparse.ArgumentParser()
ap.add_argument('--out', required=True)
ap.add_argument('--stage', required=True)
ap.add_argument('--since', type=float, required=True)
ap.add_argument('--stamp-file', required=True)
a = ap.parse_args()

line = ''
for l in open(a.stamp_file, encoding='utf-8'):
    if l.startswith('# provenance'):
        line = l.rstrip('\r\n'); break
m = STAMP_RE.match(line)
if not m or m.group('dirty') or m.group('pin') != '1':
    print('REFUSED: stamp line is missing, DIRTY or pin_ok != 1: %r' % line, file=sys.stderr)
    sys.exit(2)

TEXT = ('.csv', '.tsv', '.txt', '.log')
manifest = os.path.join(a.out, 'MANIFEST.tsv')
seen = set()
if os.path.exists(manifest):
    for l in open(manifest, encoding='utf-8'):
        parts = l.rstrip('\n').split('\t')
        if len(parts) >= 2:
            seen.add(parts[1])

def sha(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()

def has_stamp(p):
    # The same header rule as make_numbers.py read_stamp: the stamp counts only inside
    # the leading run of '#' lines (first 5 lines). A '# provenance' line further down,
    # e.g. the one mmscore.runProvenance(1) prints into a stage's MATLAB log, is not a
    # stamp (dry run 2026-10-01: logs/preflight.log and logs/cocome.log were skipped).
    with open(p, encoding='utf-8', errors='replace') as f:
        for _ in range(5):
            l = f.readline()
            if not l:
                return False
            if l.startswith('# provenance'):
                return True
            if not l.startswith('#'):
                return False
    return False

rows, fails = [], []
for dirpath, _, files in os.walk(a.out):
    rel_dir = os.path.relpath(dirpath, a.out).replace(os.sep, '/')
    for fn in files:
        p = os.path.join(dirpath, fn)
        rel = os.path.relpath(p, a.out).replace(os.sep, '/')
        if fn in ('MANIFEST.tsv', 'STRAY.txt', 'STAMP_FAILURES.txt') or fn.endswith('.stamp'):
            continue
        if a.stage != 'final' and (rel_dir.startswith('catch') or os.path.getmtime(p) < a.since):
            continue
        if rel in seen:
            continue
        low = fn.lower()
        if low.endswith(TEXT) and not has_stamp(p):
            body = open(p, 'rb').read()
            with open(p, 'wb') as f:
                f.write((line + '\n').encode('utf-8'))
                f.write(body)
        if low.endswith(TEXT) and not has_stamp(p):
            fails.append(rel + ': no stamp in the header after stamping')
        elif low.endswith('.json'):
            try:
                doc = json.load(open(p, encoding='utf-8'))
                if not (isinstance(doc, dict) and 'provenance' in doc):
                    fails.append(rel + ': no top-level "provenance"')
            except Exception as ex:
                fails.append('%s: unreadable JSON (%s)' % (rel, ex))
        rows.append((a.stage, rel, os.path.getsize(p), sha(p)))

new = not os.path.exists(manifest)
with open(manifest, 'a', encoding='utf-8', newline='\n') as mf:
    if new:
        mf.write(line + '\n')
        mf.write('stage\tpath\tbytes\tsha256\n')
    for r in rows:
        mf.write('%s\t%s\t%d\t%s\n' % r)

if a.stage == 'final':
    # every recorded file must still have the recorded bytes (v21: logs/a8_inputs.log
    # was appended to after it was recorded)
    for l in open(manifest, encoding='utf-8'):
        parts = l.rstrip('\n').split('\t')
        if len(parts) == 4 and parts[0] != 'stage' and not l.startswith('#'):
            p = os.path.join(a.out, parts[1])
            if not os.path.exists(p) or sha(p) != parts[3]:
                fails.append(parts[1] + ': changed after it was recorded in MANIFEST.tsv')

if fails:
    with open(os.path.join(a.out, 'STAMP_FAILURES.txt'), 'a', encoding='utf-8', newline='\n') as f:
        f.write('\n'.join(fails) + '\n')

if a.stage == 'final':
    repo = subprocess.run(['git', '-C', a.out, 'rev-parse', '--show-toplevel'], capture_output=True, text=True).stdout.strip()
    st = subprocess.run(['git', '-C', repo, 'status', '--porcelain'], capture_output=True, text=True).stdout
    with open(os.path.join(a.out, 'STRAY.txt'), 'w', encoding='utf-8', newline='\n') as f:
        f.write(line + '\n')
        f.write('files the run changed in the checkout, outside the ignored output directory (git status --porcelain):\n')
        f.write(st if st.strip() else '(none)\n')
print('stamped/recorded %d file(s) for stage %s; %d stamp failure(s)' % (len(rows), a.stage, len(fails)))
sys.exit(3 if fails else 0)
