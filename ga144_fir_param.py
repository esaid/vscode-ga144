#!/usr/bin/env python3
"""Filtre FIR réglable sur le nœud 616 (examples/fir617_param.ga).

  python ga144_fir_param.py COM12 [options] [-i]

  --filtre moyenne | passe-bas | passe-haut | direct
  --fc 0.1          coupure du passe-bas, en cycles par échantillon (0 à 0.5)
  --coefs c0 ... c7 huit coefficients libres, entre -1 et 1
  --offset 290      niveau moyen du DAC (pas de 0 à 511)
  --a1 70 --p1 64   amplitude (pas) et période (échantillons) de la sinusoïde 1
  --a2 30 --p2 8    idem pour la sinusoïde 2
  --nom fir617      nom des fichiers de résultats (.csv et .png)
  -i                ensuite, saisir d'autres options sans redémarrer la carte
  --ga-tools DIR    dossier du paquet ga_tools

Écrit NOM.csv, et NOM.png si matplotlib est installé, à côté de ce script.
"""
import argparse
import cmath
import csv
import math
import os
import shlex
import sys
import time

import ga144_terminal as term
from ga144_fir import N, receive

HERE = os.path.dirname(os.path.abspath(__file__))
PROGRAM = os.path.join(HERE, 'examples', 'fir617_param_.ga')
TAPS = 8


class Parser(argparse.ArgumentParser):
    def error(self, message):
        raise ValueError(message)


def options():
    p = Parser(add_help=False)
    p.add_argument('--filtre', default='moyenne',
                   choices=['moyenne', 'passe-bas', 'passe-haut', 'direct'])
    p.add_argument('--fc', type=float, default=0.1)
    p.add_argument('--coefs', type=float, nargs=TAPS)
    p.add_argument('--offset', type=int, default=290)
    p.add_argument('--a1', type=int, default=70)
    p.add_argument('--p1', type=float, default=64)
    p.add_argument('--a2', type=int, default=30)
    p.add_argument('--p2', type=float, default=8)
    p.add_argument('--nom', default='fir617')
    return p


def coefficients(o):
    if o.coefs:
        return o.coefs
    if o.filtre == 'direct':
        return [1.0] + [0.0] * (TAPS - 1)
    if o.filtre == 'moyenne':
        return [1 / TAPS] * TAPS
    if o.filtre == 'passe-haut':
        return [(-1) ** i / TAPS for i in range(TAPS)]
    if not 0 < o.fc <= 0.5:
        raise ValueError('--fc doit être entre 0 et 0.5')
    h = []
    for i in range(TAPS):
        t = i - (TAPS - 1) / 2
        window = 0.54 - 0.46 * math.cos(2 * math.pi * i / (TAPS - 1))
        h.append(math.sin(2 * math.pi * o.fc * t) / (math.pi * t) * window)
    total = sum(h)
    return [v / total for v in h]


def command(o):
    """Les 13 mots envoyés au GA144 et les coefficients quantifiés."""
    if not o.nom or any(c in '\\/:*?"<>|' for c in o.nom):
        raise ValueError('--nom : un nom de fichier simple, sans dossier')
    if abs(o.offset) - abs(o.a1) - abs(o.a2) < 0 or \
            o.offset + abs(o.a1) + abs(o.a2) > 511 or min(o.a1, o.a2) < 0:
        raise ValueError('le signal doit rester entre 0 et 511')
    if min(o.p1, o.p2) < 2:
        raise ValueError('la période doit être d\'au moins 2 échantillons')
    h = coefficients(o)
    if any(abs(c) > 1 for c in h) or sum(abs(c) for c in h) > 3:
        raise ValueError('coefficients : chacun entre -1 et 1, somme des '
                         'valeurs absolues au plus 3')
    q = [max(-0x20000, min(0x1FFFF, round(c * 0x20000))) for c in h]
    inc1, inc2 = round(65536 / o.p1), round(65536 / o.p2)
    words = [o.offset, o.a1, inc1, o.a2, inc2] + q
    return [w & 0x3FFFF for w in words], [c / 0x20000 for c in q], (inc1, inc2)


def solve(m, v):
    n = len(v)
    for i in range(n):
        p = max(range(i, n), key=lambda r: abs(m[r][i]))
        m[i], m[p], v[i], v[p] = m[p], m[i], v[p], v[i]
        for r in range(i + 1, n):
            f = m[r][i] / m[i][i]
            m[r] = [a - f * b for a, b in zip(m[r], m[i])]
            v[r] -= f * v[i]
    x = [0.0] * n
    for i in reversed(range(n)):
        x[i] = (v[i] - sum(m[i][j] * x[j] for j in range(i + 1, n))) / m[i][i]
    return x


def amplitudes(values, freqs):
    """Moindres carrés : constante + sinusoïdes, hors transitoire."""
    rows = []
    for n in range(TAPS, len(values)):
        r = [1.0]
        for f in freqs:
            r.append(math.cos(2 * math.pi * f * n))
            if f != 0.5:
                r.append(math.sin(2 * math.pi * f * n))
        rows.append(r)
    y = values[TAPS:]
    k = len(rows[0])
    m = [[sum(r[i] * r[j] for r in rows) for j in range(k)] for i in range(k)]
    c = solve(m, [sum(r[i] * s for r, s in zip(rows, y)) for i in range(k)])
    out, i = [], 1
    for f in freqs:
        width = 1 if f == 0.5 else 2
        out.append(math.hypot(*c[i:i + width]))
        i += width
    return out


def report(o, words, h, incs):
    vss, vdd = words[:2]
    if vss <= vdd:
        raise ValueError('calibration incohérente : VSS %d, VDD %d' % (vss, vdd))
    dac = words[2::3]
    adc = words[3::3]
    fir = [w - 0x40000 if w & 0x20000 else w for w in words[4::3]]
    scale = 1800 / (vss - vdd)
    x = [8 * (vss - k) for k in adc]
    ref = [sum(h[i] * x[n - i] for i in range(TAPS) if n >= i) for n in range(N)]
    mv = [v / 8 * scale for v in x]
    out = [v / 8 * scale for v in fir]
    diff = [a - b for a, b in zip(fir, ref)]

    print('coefficients :', ' '.join('%.4f' % c for c in h))
    print('VSS %d  VDD %d   DAC %d .. %d' % (vss, vdd, min(dac), max(dac)))
    print('écart GA144 - calcul PC : %.1f .. %.1f (en 1/8 de comptage)'
          % (min(diff), max(diff)))
    freqs, labels = [], []
    for period, a, inc in ((o.p1, o.a1, incs[0]), (o.p2, o.a2, incs[1])):
        f = inc / 65536
        if a and f not in freqs and f <= 0.5:
            freqs.append(f)
            labels.append(period)
    if freqs:
        print('période    entrée mV  sortie mV    gain  théorie')
        for period, f, a, b in zip(labels, freqs, amplitudes(mv, freqs),
                                   amplitudes(out, freqs)):
            gain = abs(sum(c * cmath.exp(-2j * math.pi * f * i)
                           for i, c in enumerate(h)))
            print('%7g %12.1f %10.1f %7.3f %8.3f' % (period, a, b, b / a, gain))

    csv_path = os.path.join(HERE, o.nom + '.csv')
    with open(csv_path, 'w', newline='') as f:
        w = csv.writer(f)
        w.writerow(['n', 'dac', 'adc', 'mv', 'fir', 'fir_mv', 'ref_pc'])
        for n in range(N):
            w.writerow([n, dac[n], adc[n], round(mv[n], 1), fir[n],
                        round(out[n], 1), round(ref[n], 1)])
    print('écrit', csv_path)

    try:
        import matplotlib
        matplotlib.use('Agg')
        import matplotlib.pyplot as plt
    except ImportError:
        return
    png_path = os.path.join(HERE, o.nom + '.png')
    fig, (a, b, c) = plt.subplots(3, 1, figsize=(11, 8))
    a.plot(mv)
    a.set_title('entrée relue sur 617.ai (mV)')
    b.plot(out, color='C1')
    b.sharex(a)
    b.set_title('sortie du filtre sur le nœud 616 (mV)')
    b.set_xlabel('échantillon')
    fs = [i / 400 for i in range(201)]
    c.plot(fs, [abs(sum(v * cmath.exp(-2j * math.pi * f * i)
                        for i, v in enumerate(h))) for f in fs], color='C2')
    for f in freqs:
        c.axvline(f, color='gray', linestyle=':')
    c.set_title('gain théorique du filtre (pointillés : les sinusoïdes)')
    c.set_xlabel('fréquence (cycles par échantillon)')
    fig.tight_layout()
    fig.savefig(png_path, dpi=100)
    plt.close(fig)
    print('écrit', png_path)


class Kit:
    """Le programme compilé une fois, redémarré seulement en cas d'échec."""

    def __init__(self, port_name):
        self.name = port_name
        self.chips = term.compile_file(PROGRAM)
        self.port = None

    def measure(self, words, tries=10):
        data = b''.join(term.encode18(w) for w in words)
        for i in range(1, tries + 1):
            if self.port is None:
                self.port = term.boot(self.name, PROGRAM, self.chips)
                time.sleep(0.1)
            self.port.reset_input_buffer()
            self.port.write(data)
            self.port.flush()
            try:
                result = receive(self.port)
                if len(result) == 2 + 3 * N:
                    return result
                print('essai %d : réponse inattendue' % i)
            except SystemExit as e:
                print('essai %d : %s' % (i, e))
            self.close()
        raise SystemExit('aucune réponse en %d essais' % tries)

    def close(self):
        if self.port:
            self.port.close()
            self.port = None


def main():
    args = sys.argv[1:]
    if '--ga-tools' in args:
        i = args.index('--ga-tools')
        sys.path.insert(0, os.path.abspath(args[i + 1]))
        del args[i:i + 2]
    if not args or args[0].startswith('-'):
        raise SystemExit(__doc__)
    port_name = args.pop(0)
    interactive = '-i' in args
    args = [a for a in args if a != '-i']
    try:
        o = options().parse_args(args)
        command(o)
    except ValueError as e:
        raise SystemExit('%s\n%s' % (e, __doc__))
    if not os.path.exists(PROGRAM):
        raise SystemExit('pré-compiler d\'abord examples/fir617_param.ga')
    kit = Kit(port_name)
    try:
        while True:
            if o is not None:
                words, h, incs = command(o)
                report(o, kit.measure(words), h, incs)
            if not interactive:
                break
            try:
                line = input('options (vide pour quitter) > ').strip()
            except (EOFError, KeyboardInterrupt):
                break
            if not line:
                break
            try:
                o = options().parse_args(shlex.split(line))
                command(o)
            except ValueError as e:
                print(e)
                o = None
    finally:
        kit.close()


if __name__ == '__main__':
    main()
