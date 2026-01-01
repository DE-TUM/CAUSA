"""Rebuild the paper figures and the generated table. Each step writes only into its RQ's results folder.

usage: python figsrc/build_figures.py            (from the CAUSA root; needs pdflatex and pdftoppm)

  ut_landscape  data: eval/rq4_adjust/ut_landscape/a11_landscape.py (grid and boundaries from the A5 UT records;
                      stamped, so it runs first, while the tree is clean)
                -> results/rq4_adjust/figures/{data/, ut_landscape.tex, .pdf, .png}
                   (the grid CSVs of that run go to results/rq4_adjust/rerun/ut_landscape/)
  rq_panels     data: figsrc/make_attr_data.py (left panel, from results/rq3_score/data/attribution.csv)
                      figsrc/make_fig_data.py  (right panel, from the A5 records in results/rq4_adjust/data/a5)
                -> results/rq3_score/figures/{data/, rq_panels.tex, .pdf, .png}
                   (the right panel's records live in rq4_adjust; see results/rq4_adjust/figures/README.md)
  t3_joint      figsrc/make_table3.py -> results/rq4_adjust/tables/t3_joint.tex
pdflatex runs twice in the figure's results folder with TEXINPUTS=figsrc (for common.tex). The build date
pdfTeX writes into the PDF (/CreationDate, /ModDate, /ID) is fixed to the commit time of HEAD
(SOURCE_DATE_EPOCH, FORCE_SOURCE_DATE=1), so the same commit always yields the same PDF bytes. The preview is
pdftoppm at 200 dpi. Prints each output path and its build time.
"""
import os
import shutil
import subprocess
import sys
import time

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
FIG = os.path.join(ROOT, 'figsrc')


def run(cmd, cwd=ROOT, env=None):
    r = subprocess.run(cmd, cwd=cwd, env=env, capture_output=True, text=True)
    if r.returncode != 0:
        sys.stdout.write(r.stdout[-2000:] + r.stderr[-2000:])
        raise SystemExit('FAILED: %s' % ' '.join(cmd))
    return r


def latex(name, rq):
    out = os.path.join(ROOT, 'results', rq, 'figures')
    shutil.copyfile(os.path.join(FIG, name + '.tex'), os.path.join(out, name + '.tex'))
    epoch = run(['git', '-C', ROOT, 'log', '-1', '--format=%ct']).stdout.strip()
    env = dict(os.environ, TEXINPUTS=FIG + os.pathsep, SOURCE_DATE_EPOCH=epoch, FORCE_SOURCE_DATE='1')
    for _ in range(2):
        run(['pdflatex', '-interaction=nonstopmode', '-halt-on-error', name + '.tex'], cwd=out, env=env)
    for ext in ('.aux', '.log'):
        if os.path.isfile(os.path.join(out, name + ext)):
            os.remove(os.path.join(out, name + ext))
    run(['pdftoppm', '-r', '200', '-png', '-singlefile', name + '.pdf', name], cwd=out)
    return [os.path.join(out, name + e) for e in ('.tex', '.pdf', '.png')]


def main():
    py = sys.executable
    t0 = time.time()
    rerun = os.path.join(ROOT, 'results', 'rq4_adjust', 'rerun', 'ut_landscape')
    figdata = os.path.join(ROOT, 'results', 'rq4_adjust', 'figures', 'data')
    os.makedirs(rerun, exist_ok=True)
    run([py, os.path.join(ROOT, 'eval', 'rq4_adjust', 'ut_landscape', 'a11_landscape.py'), rerun, figdata])
    outs = latex('ut_landscape', 'rq4_adjust')
    print('ut_landscape %5.1f s  %s' % (time.time() - t0, '  '.join(os.path.relpath(o, ROOT) for o in outs)))
    t0 = time.time()
    run([py, os.path.join(FIG, 'make_attr_data.py'), os.path.join(ROOT, 'results', 'rq3_score', 'data', 'attribution.csv')])
    run([py, os.path.join(FIG, 'make_fig_data.py')])
    outs = latex('rq_panels', 'rq3_score')
    print('rq_panels   %5.1f s  %s' % (time.time() - t0, '  '.join(os.path.relpath(o, ROOT) for o in outs)))
    t0 = time.time()
    run([py, os.path.join(FIG, 'make_table3.py')], cwd=FIG)
    print('t3_joint    %5.1f s  %s' % (time.time() - t0, os.path.join('results', 'rq4_adjust', 'tables', 't3_joint.tex')))


if __name__ == '__main__':
    main()
