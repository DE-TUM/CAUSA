"""PNG preview of a LaTeX float (figure or table) written by a figsrc generator: the float is set in a standalone
page (column width 3.5 in, Times, booktabs) in a temporary folder, and only <name>.png is written beside the .tex."""
import os
import re
import shutil
import subprocess
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))


def render(tex_path, kind, width_in=3.5):
    body = open(tex_path, encoding='utf-8').read()
    body = re.sub(r'\\begin\{%s\}(\[[^\]]*\])?' % kind, '', body)
    body = body.replace('\\end{%s}' % kind, '').replace('\\caption{', '\\captionof{%s}{' % kind)
    body = re.sub(r'\\label\{[^}]*\}', '', body)
    doc = ('\\documentclass[border=4pt]{standalone}\n\\input{common}\n\\usepackage{booktabs}\n'
           '\\usepackage{caption}\n\\captionsetup{font=footnotesize}\n\\begin{document}\n'
           '\\begin{minipage}{%.2fin}\n%s\n\\end{minipage}\n\\end{document}\n' % (width_in, body))
    tmp = tempfile.mkdtemp(prefix='causa_preview_')
    try:
        open(os.path.join(tmp, 'p.tex'), 'w', encoding='utf-8').write(doc)
        env = dict(os.environ, TEXINPUTS=HERE + os.pathsep)
        r = subprocess.run(['pdflatex', '-interaction=nonstopmode', '-halt-on-error', 'p.tex'], cwd=tmp, env=env, capture_output=True, text=True)
        if r.returncode != 0:
            raise SystemExit('preview failed for %s:\n%s' % (tex_path, r.stdout[-1500:]))
        subprocess.run(['pdftoppm', '-r', '200', '-png', '-singlefile', 'p.pdf', 'p'], cwd=tmp, check=True)
        png = os.path.splitext(tex_path)[0] + '.png'
        shutil.copyfile(os.path.join(tmp, 'p.png'), png)
        return png
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
