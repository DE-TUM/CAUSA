"""3e5ed1fa: verify every file against MANIFEST.md and list the files that differ from the ee7ed650 export.
usage: python -I verify_export.py <new export> <old export>"""
import hashlib
import os
import re
import sys

N, O = sys.argv[1:3]
man = dict(re.findall(r'\| `([^`]+)` \| `[^`]+` \| [\d,]+ \| `([0-9a-f]{64})` \|', open(os.path.join(N, 'MANIFEST.md'), encoding='utf-8').read()))
bad = [p for p, h in man.items() if hashlib.sha256(open(os.path.join(N, p), 'rb').read()).hexdigest() != h]
print('manifest entries', len(man), 'hash mismatches', bad)
diff = [p for p in sorted(man) if not os.path.exists(os.path.join(O, p)) or open(os.path.join(N, p), 'rb').read() != open(os.path.join(O, p), 'rb').read()]
print('differ from ee7ed650:', diff)
on = sorted(os.path.relpath(os.path.join(d, f), N).replace(os.sep, '/') for d, _, fs in os.walk(N) for f in fs)
print('files on disk not in the manifest:', [f for f in on if f not in man and f != 'MANIFEST.md'])
