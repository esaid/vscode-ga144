#!/usr/bin/env python3
"""Wiring diagram GA144 -> TXS0108E -> PCM5102A, two-page PDF (matplotlib).

  python source_python/schema_pcm5102a.py [file.pdf]
"""
import sys

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.backends.backend_pdf import PdfPages  # noqa: E402
from matplotlib.patches import Circle, FancyBboxPatch, Rectangle  # noqa: E402

OUT = sys.argv[1] if len(sys.argv) > 1 else 'documentation/pcm5102a_cablage.pdf'
W, H = 1300, 900
ORANGE, BLUE, GREY, RED = '#d97a06', '#1a5fa8', '#666666', '#c62828'
TITLE = 'GA144 vers PCM5102A : horloge 6 MHz par FT232RL'


def page():
    fig = plt.figure(figsize=(13, 9))
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, W)
    ax.set_ylim(H, 0)
    ax.axis('off')
    return fig, ax


def text(ax, x, y, s, size=11, color='#222222', ha='left', bold=False):
    ax.text(x, y, s, fontsize=size * 0.9, color=color, ha=ha, va='center',
            fontweight='bold' if bold else 'normal')


def box(ax, x, y, w, h, title):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle='round,pad=0,rounding_size=10',
                                fc='#f4f5f7', ec='#333333', lw=1.4))
    text(ax, x + w / 2, y + 28, title, 13, ha='center', bold=True)


def wire(ax, points, color, arrow=False):
    xs, ys = zip(*points)
    ax.plot(xs, ys, color=color, lw=1.8, solid_capstyle='round')
    if arrow:
        ax.annotate('', xy=points[-1], xytext=points[-2],
                    arrowprops=dict(arrowstyle='-|>', color=color, lw=1.8,
                                    shrinkA=0, shrinkB=0))


def dot(ax, x, y, color):
    ax.add_patch(Circle((x, y), 4.5, color=color))


def resistor(ax, x, y, label, vertical=False):
    w, h = (18, 44) if vertical else (54, 18)
    ax.add_patch(Rectangle((x - w / 2, y - h / 2), w, h, fc='white', ec='#222222',
                           lw=1.4, zorder=3))
    if vertical:
        text(ax, x + 18, y, label)
    else:
        text(ax, x, y - 22, label, ha='center')


def ground(ax, x, y):
    for i, half in enumerate((16, 10, 4)):
        wire(ax, [(x - half, y + 7 * i), (x + half, y + 7 * i)], '#222222')


def schema():
    fig, ax = page()
    text(ax, 40, 40, TITLE, 19, bold=True)
    box(ax, 40, 95, 310, 490, 'Carte GA144')
    box(ax, 520, 95, 260, 395, 'TXS0108E')
    box(ax, 945, 95, 310, 490, 'Module PCM5102A')
    box(ax, 520, 635, 260, 185, '')
    text(ax, 650, 725, 'FT232RL', 13, ha='center', bold=True)

    # 1.8 V and 3.3 V
    text(ax, 330, 165, '1.8v', ha='right')
    wire(ax, [(350, 165), (520, 165)], ORANGE)
    wire(ax, [(440, 165), (440, 215), (520, 215)], ORANGE)
    dot(ax, 440, 165, ORANGE)
    text(ax, 395, 150, '1,8 V', color=ORANGE, ha='center')
    text(ax, 538, 165, 'VA')
    text(ax, 538, 215, 'OE')
    text(ax, 762, 165, 'VB', ha='right')
    wire(ax, [(780, 165), (945, 165)], ORANGE)
    text(ax, 900, 150, '3,3 V', color=ORANGE, ha='center')
    text(ax, 962, 165, 'A3V3 (sortie)')
    dot(ax, 855, 165, ORANGE)
    wire(ax, [(855, 165), (855, 197)], '#222222')
    wire(ax, [(837, 197), (873, 197)], '#222222')
    wire(ax, [(837, 207), (873, 207)], '#222222')
    wire(ax, [(855, 207), (855, 222)], '#222222')
    ground(ax, 855, 222)
    text(ax, 882, 203, '100 nF', 10)

    # the three signals, in the order of the module pins
    rows = (('52 (317.17)', 'A1', 'B1', 'BCK', 'BCK  3 MHz', 275),
            ('60 (517.17)', 'A2', 'B2', 'DIN', 'DIN', 330),
            ('51 (217.17)', 'A3', 'B3', 'LCK', 'LCK  46,875 kHz', 385))
    for pin, a, b, name, label, y in rows:
        text(ax, 330, y, pin, ha='right')
        wire(ax, [(350, y), (520, y)], BLUE, arrow=True)
        wire(ax, [(780, y), (945, y)], BLUE, arrow=True)
        text(ax, 466, y - 13, label, 10.5, BLUE, ha='center')
        text(ax, 862, y - 13, label, 10.5, BLUE, ha='center')
        text(ax, 538, y, a)
        text(ax, 762, y, b, ha='right')
        text(ax, 962, y, name, bold=True)
    resistor(ax, 381, 385, '')
    text(ax, 381, 407, '100 Ω', ha='center')

    # ground
    text(ax, 330, 440, 'gnd', ha='right')
    wire(ax, [(350, 440), (520, 440)], GREY)
    wire(ax, [(780, 440), (945, 440)], GREY)
    text(ax, 650, 440, 'GND', ha='center')
    text(ax, 962, 440, 'GND')
    wire(ax, [(650, 490), (650, 635)], GREY)
    text(ax, 662, 560, 'GND commun', color=GREY)
    text(ax, 1100, 500, 'Cavalier SCK fermé', color=GREY, ha='center')
    text(ax, 1100, 530, 'Broches : SCK BCK DIN LCK GND VIN', 10.5, GREY, ha='center')

    # 6 MHz clock
    text(ax, 70, 550, 'Vin +')
    text(ax, 185, 550, '59 (417.17)')
    wire(ax, [(520, 680), (230, 680), (230, 585)], BLUE, arrow=True)
    resistor(ax, 385, 680, '100 Ω')
    text(ax, 470, 665, '6 MHz', color=BLUE, ha='center')
    text(ax, 538, 680, 'PWREN')

    # 5 V
    text(ax, 762, 680, '5V', ha='right')
    wire(ax, [(780, 680), (1100, 680), (1100, 585)], RED, arrow=True)
    text(ax, 1100, 558, 'VIN', ha='center')
    dot(ax, 870, 680, RED)
    wire(ax, [(870, 680), (870, 860), (80, 860), (80, 585)], RED, arrow=True)
    text(ax, 985, 665, '5 V', color=RED, ha='center')

    # VCCIO
    text(ax, 538, 770, 'Centre JP1 (VCCIO)')
    text(ax, 538, 798, 'Cavalier JP1 retiré', 10.5, GREY)
    wire(ax, [(250, 745), (480, 745), (480, 770), (520, 770)], ORANGE)
    text(ax, 240, 745, '1,8 V', color=ORANGE, ha='right')
    dot(ax, 340, 745, ORANGE)
    wire(ax, [(340, 745), (340, 815)], '#222222')
    resistor(ax, 340, 780, '470 Ω (selon mesure)', vertical=True)
    ground(ax, 340, 815)

    text(ax, 40, 885, 'Les deux points marqués 1,8 V (carte GA144 et centre JP1) sont reliés. '
         'Broche 3.3V du FT232RL : ne pas connecter.', 11, GREY)
    return fig


def table(ax, y, columns, widths, rows):
    for cells, bold in [(columns, True)] + [(r, False) for r in rows]:
        x = 60
        for cell, width in zip(cells, widths):
            text(ax, x, y, cell, 11.5, bold=bold)
            x += width
        wire(ax, [(50, y + 16), (1250, y + 16)], '#cccccc')
        y += 32
    return y


def notes():
    fig, ax = page()
    text(ax, 40, 40, 'Câblage et vérifications', 19, bold=True)
    y = table(ax, 90, ('De', 'Vers', 'Remarque'), (340, 420, 400), (
        ('FT232RL 5V', 'GA144 Vin + et PCM5102A VIN', 'Vérifier que le régulateur accepte 5 V'),
        ('GA144 1.8v', 'TXS0108E VA et OE', ''),
        ('GA144 1.8v', 'FT232RL centre de JP1', 'Cavalier JP1 retiré'),
        ('PCM5102A A3V3', 'TXS0108E VB', '100 nF entre VB et GND'),
        ('FT232RL PWREN (CBUS3)', '100 Ω, puis GA144 pastille 59', 'FT_PROG : CBUS3 = CLK6'),
        ('GA144 pastille 52', 'TXS0108E A1 / B1, puis BCK', 'BCK 3 MHz'),
        ('GA144 pastille 60', 'TXS0108E A2 / B2, puis DIN', 'Données I2S'),
        ('GA144 pastille 51', '100 Ω, TXS0108E A3 / B3, puis LCK', 'LCK 46,875 kHz'),
        ('GND', 'Commun aux quatre cartes', ''),
        ('1,8 V', '470 Ω, puis GND', 'Inutile si le 1,8 V reste stable au repos')))
    text(ax, 40, y + 30, 'Mesures avant de relier les signaux', 14, bold=True)
    y = table(ax, y + 70, ('Point', 'Valeur attendue'), (340, 820), (
        ('VA, OE et centre de JP1', '1,8 V, jamais plus de 2,0 V'),
        ('VB et A3V3', '3,3 V'),
        ('Vin GA144 et VIN PCM5102A', 'Environ 5 V'),
        ('PWREN', '6 MHz, amplitude 1,8 V')))
    text(ax, 40, y + 30, 'Ponts du module PCM5102A', 14, bold=True)
    text(ax, 60, y + 68, 'H1L (FLT) = L     H2L (DEMP) = L     H3L (XSMT) = H     '
         'H4L (FMT) = L     Cavalier SCK fermé', 11.5)
    text(ax, 60, y + 100, 'Broches du module dans l’ordre : SCK, BCK, DIN, LCK, GND, VIN '
         '(DIN est avant LCK).', 11.5)
    return fig


with PdfPages(OUT) as pdf:
    for f in (schema(), notes()):
        pdf.savefig(f)
        plt.close(f)
print(OUT)
