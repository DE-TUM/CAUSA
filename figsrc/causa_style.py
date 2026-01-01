"""Shared style of the evaluation exhibits (matplotlib). LaTeX tables and listings use figsrc/common.tex.

serif 8 pt base, 6.5 pt tick labels, 6.4 pt legends; axes linewidth 0.5, no top/right spines, no legend frame;
PDFs with embedded TrueType fonts (fonttype 42) and a tight bounding box; no titles and no text inside axes
other than axis labels, tick labels and legends.
"""
import os

import matplotlib

matplotlib.use('Agg')
import matplotlib.pyplot as plt  # noqa: E402

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))

# shared palette (all figures); each colour has one meaning. Magnitudes that are neither good nor bad use a
# neutral grey scale (#F6F4F2 - #C9CED6 - MUTED - INK).
SRC_OTHER = '#3C5488'   # source in another model than the scoped element
SRC_OWN = '#4DBBD5'     # source in the model of the scoped element
OK = '#21918C'          # rule holds
VIOL = '#CC4778'        # violated / excess (fills)
VIOL_INK = '#CC4778'    # any text or line that means violated
INK = '#243449'         # bounds, ticks, CAUSA optimum, declared point, axes
MUTED = '#596779'       # secondary lines (mount fixed)
# adjust_ut diverging map, r_hat/eps = 0 ... 1 (centre) ... 4
UT_MAP = ['#0F5F5C', OK, '#9CCFCC', '#F7F7F5', '#EDB6CB', VIOL, '#8A2752']
PALETTE = None          # None: the default above, outputs unsuffixed; n: set_palette(n), outputs <name>_n

# alternative palettes (figsrc/*.py --palette n); INK and MUTED are the same in all
PALETTES = {
    1: dict(SRC_OTHER='#3C5488', SRC_OWN='#4DBBD5', OK='#21918C', VIOL='#CC4778', VIOL_INK='#CC4778',
            UT_MAP=['#0F5F5C', '#21918C', '#9CCFCC', '#F7F7F5', '#EDB6CB', '#CC4778', '#8A2752']),
    2: dict(SRC_OTHER='#3C5488', SRC_OWN='#4DBBD5', OK='#00A087', VIOL='#E64B35', VIOL_INK='#E64B35',
            UT_MAP=['#006B5A', '#00A087', '#8FD3C5', '#F7F7F5', '#F4ADA3', '#E64B35', '#9E2A1A']),
    3: dict(SRC_OTHER='#440154', SRC_OWN='#31688E', OK='#00A087', VIOL='#E64B35', VIOL_INK='#E64B35',
            UT_MAP=['#006B5A', '#00A087', '#8FD3C5', '#F7F7F5', '#F4ADA3', '#E64B35', '#9E2A1A']),
    4: dict(SRC_OTHER='#440154', SRC_OWN='#31688E', OK='#35B779', VIOL='#FDE725', VIOL_INK='#8A7400',
            UT_MAP=['#1E7A4C', '#35B779', '#A6DDBA', '#F7F7F5', '#FEF4A8', '#FDE725', '#8A7400']),
}


def _hex(c):
    return '#%02X%02X%02X' % tuple(int(round(255 * v)) for v in c)


def _rgb(h):
    h = h.lstrip('#')
    return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))


def darken_hex(h, t):
    """mix with black by fraction t."""
    return _hex([v * (1 - t) for v in _rgb(h)])


def tint_hex(h, share):
    """SHARE of the colour, the rest white (share 0.45 = a 45 % tint)."""
    return _hex([1 - share * (1 - v) for v in _rgb(h)])


def contrast_ratio(a, b):
    """WCAG 2 contrast ratio of two hex colours."""
    def lum(h):
        lin = [v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in _rgb(h)]
        return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]
    x, y = sorted((lum(a), lum(b)), reverse=True)
    return (x + 0.05) / (y + 0.05)


def derived_palette(src_other, src_own, ok, viol, ink_darken=0.3):
    """a palette from four colours: adjust_ut map OK darkened 40 % - OK - OK 45 % tint - #F7F7F5 - VIOL 45 % tint -
    VIOL - VIOL darkened 40 %; VIOL_INK = VIOL darkened by INK_DARKEN where VIOL has below 3:1 on white."""
    return dict(SRC_OTHER=src_other, SRC_OWN=src_own, OK=ok, VIOL=viol,
                VIOL_INK=viol if contrast_ratio(viol, '#FFFFFF') >= 3 else darken_hex(viol, ink_darken),
                UT_MAP=[darken_hex(ok, 0.4), ok, tint_hex(ok, 0.45), '#F7F7F5', tint_hex(viol, 0.45), viol,
                        darken_hex(viol, 0.4)])


# palette study P1-P30 (SRC_OTHER, SRC_OWN, OK, VIOL); outputs <name>_Pk
_P = """#0072B2 #E69F00 #009E73 #D55E00|#4477AA #CCBB44 #228833 #EE6677|#0077BB #EE7733 #009988 #CC3311|
#332288 #DDCC77 #44AA99 #882255|#004488 #DDAA33 #6699CC #BB5566|#377EB8 #984EA3 #4DAF4A #E41A1C|
#7570B3 #D95F02 #1B9E77 #E7298A|#8DA0CB #FC8D62 #66C2A5 #E78AC3|#4E79A7 #F28E2B #59A14F #E15759|
#5778A4 #E49444 #85B6B2 #D1615D|#648FFF #785EF0 #FFB000 #DC267F|#5E81AC #B48EAD #A3BE8C #BF616A|
#268BD2 #6C71C4 #2AA198 #DC322F|#006BA2 #3EBCD2 #379A8B #DB444B|#0F5499 #990F3D #593380 #FF7FAA|
#3C5488 #4DBBD5 #00A087 #E64B35|#00468B #42B540 #0099B4 #ED0000|#0072B5 #E18727 #20854E #BC3C29|
#374E55 #DF8F44 #00A1D5 #B24745|#3B4992 #008B45 #631879 #EE0000|#440154 #31688E #35B779 #FDE725|
#00204D #575C6D #A69D75 #FFEA46|#0D0887 #9C179E #ED7953 #F0F921|#4A6C6F #846075 #AF9AB2 #C4573A|
#03045E #0077B6 #90E0EF #E76F51|#2D6A4F #52B788 #B7E4C7 #9D0208|#334155 #64748B #94A3B8 #F97316|
#3730A3 #818CF8 #C7D2FE #D97706|#0F766E #5EEAD4 #99F6E4 #E11D48|#A0C4FF #BDB2FF #CAFFBF #FFADAD"""
for _k, _q in enumerate(_P.replace('\n', '').split('|'), 1):
    PALETTES['P%d' % _k] = derived_palette(*_q.split())
# P31 Trace, P32 Ink & ember, P33 Quiet; text in VIOL darkened 15 % (not 30 %) where below 3:1 on white
PALETTES['P31'] = derived_palette('#2F5D8A', '#8DB8D8', '#2A9D8F', '#D1495B', ink_darken=0.15)
PALETTES['P32'] = derived_palette('#243F73', '#6F95C9', '#4A9C82', '#E07A3F', ink_darken=0.15)
PALETTES['P33'] = derived_palette('#3A4D6B', '#9AAAC4', '#5B9A8B', '#B5485C', ink_darken=0.15)


def set_palette(n):
    """switch the module colours to PALETTES[n]; out_name() then appends _n to every output."""
    global PALETTE
    globals().update(PALETTES[n])
    PALETTE = n


def palette_arg(argv):
    """the n of '--palette n' in argv (an int, or a key such as 'P7'), or None."""
    if '--palette' not in argv:
        return None
    v = argv[argv.index('--palette') + 1]
    return int(v) if v.isdigit() else v


def out_name(path_no_ext):
    return path_no_ext if PALETTE is None else '%s_%s' % (path_no_ext, PALETTE)

RC = {
    'text.color': INK,
    'axes.labelcolor': INK,
    'axes.edgecolor': INK,
    'xtick.color': INK,
    'ytick.color': INK,
    'xtick.labelcolor': INK,
    'ytick.labelcolor': INK,
    'legend.labelcolor': INK,
    'font.family': 'serif',
    'font.serif': ['Times New Roman', 'Times', 'STIXGeneral', 'DejaVu Serif'],
    'mathtext.fontset': 'stix',
    'font.size': 8,
    'axes.labelsize': 8,
    'xtick.labelsize': 6.5,
    'ytick.labelsize': 6.5,
    'legend.fontsize': 6.4,
    'legend.frameon': False,
    'axes.linewidth': 0.5,
    'axes.spines.top': False,
    'axes.spines.right': False,
    'xtick.major.width': 0.5,
    'ytick.major.width': 0.5,
    'xtick.major.size': 2.5,
    'ytick.major.size': 2.5,
    'pdf.fonttype': 42,
    'ps.fonttype': 42,
    'savefig.bbox': 'tight',
    'savefig.pad_inches': 0.01,
    'axes.titlesize': 8,
}


def apply():
    matplotlib.rcParams.update(RC)


def lighten(hex_colour, t):
    """mix HEX_COLOUR with white by fraction t (0 = colour, 1 = white)."""
    h = hex_colour.lstrip('#')
    r, g, b = (int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))
    return (r + (1 - r) * t, g + (1 - g) * t, b + (1 - b) * t)


def save(fig, path_no_ext):
    """PDF (fonts embedded, tight box, fixed metadata date) and a 200 dpi PNG preview next to it."""
    os.makedirs(os.path.dirname(path_no_ext), exist_ok=True)
    meta = {'CreationDate': None, 'ModDate': None, 'Producer': None, 'Creator': None}
    fig.savefig(path_no_ext + '.pdf', metadata=meta)
    fig.savefig(path_no_ext + '.png', dpi=200)
    plt.close(fig)
    return path_no_ext + '.pdf', path_no_ext + '.png'
