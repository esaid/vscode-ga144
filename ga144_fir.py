#!/usr/bin/env python3
"""Boucle DAC -> ADC du nœud 617, avec ou sans filtre FIR : acquisition.

  python ga144_fir.py COM12 examples/fir617_loop_.ga [--ga-tools DIR]

Écrit les mesures dans fir617.csv, et fir617.png si matplotlib est installé.
"""
import cmath
import csv
import math
import os
import sys
import time

import ga144_terminal as term

N = 256


def receive(port, timeout=4.0):
    """Lit les mots envoyés par send (4 octets par mot) jusqu'à exit."""
    dec = term.Decoder()
    words = []
    end = time.time() + timeout
    while time.time() < end:
        for b in port.read(max(1, port.in_waiting)):
            out = dec.feed(b)
            if out is None:
                continue
            if out == '[exit]' and len(words) in (2 + 2 * N, 2 + 3 * N):
                return words
            if not out.isdigit():
                raise SystemExit('réception interrompue : %s' % out)
            words.append(int(out))
    raise SystemExit('réception incomplète : %d mots' % len(words))


def acquire(port_name, ga_file, tries=10):
    """Le démarrage série rate par moments : on recommence."""
    chips = term.compile_file(ga_file)
    for i in range(1, tries + 1):
        port = term.boot(port_name, ga_file, chips)
        try:
            return receive(port)
        except SystemExit as e:
            print('essai %d : %s' % (i, e))
        finally:
            port.close()
    raise SystemExit('aucun démarrage réussi en %d essais' % tries)


def amplitude(values, period):
    """Amplitude de la composante de période donnée, hors transitoire."""
    z = sum(v * cmath.exp(-2j * math.pi * n / period)
            for n, v in enumerate(values) if n >= 64)
    return 2 * abs(z) / (len(values) - 64)


def main():
    args = sys.argv[1:]
    if '--ga-tools' in args:
        i = args.index('--ga-tools')
        sys.path.insert(0, os.path.abspath(args[i + 1]))
        del args[i:i + 2]
    if len(args) != 2:
        raise SystemExit(__doc__)
    csv_path = os.path.abspath('fir617.csv')
    png_path = os.path.abspath('fir617.png')
    words = acquire(args[0], os.path.abspath(args[1]))

    vss, vdd = words[:2]
    if vss <= vdd:
        raise SystemExit('calibration incohérente : VSS %d, VDD %d' % (vss, vdd))
    cols = (len(words) - 2) // N
    dac = words[2::cols]
    adc = words[3::cols]
    # sortie du FIR, signée 18 bits, en huitièmes de comptage
    fir = [w - 0x40000 if w & 0x20000 else w for w in words[4::3]] if cols == 3 else None
    mv = [(vss - k) * 1800 / (vss - vdd) for k in adc]

    if fir:
        scale = 1800 / (vss - vdd)
        x = [8 * (vss - k) for k in adc]
        ref = [sum(x[max(0, n - 7):n + 1]) / 8 for n in range(N)]
        fir_mv = [y / 8 * scale for y in fir]

    with open(csv_path, 'w', newline='') as f:
        w = csv.writer(f)
        w.writerow(['n', 'dac', 'adc', 'mv'] + (['fir', 'fir_mv', 'ref_pc'] if fir else []))
        for n in range(N):
            row = [n, dac[n], adc[n], round(mv[n], 1)]
            if fir:
                row += [fir[n], round(fir_mv[n], 1), ref[n]]
            w.writerow(row)

    mean_x = sum(dac) / N
    mean_y = sum(mv) / N
    sxy = sum((x - mean_x) * (y - mean_y) for x, y in zip(dac, mv))
    sxx = sum((x - mean_x) ** 2 for x in dac)
    syy = sum((y - mean_y) ** 2 for y in mv)
    print('VSS %d  VDD %d' % (vss, vdd))
    print('DAC %d .. %d' % (min(dac), max(dac)))
    print('ADC %.0f .. %.0f mV' % (min(mv), max(mv)))
    if sxx and syy:
        slope = sxy / sxx
        print('pente %.2f mV par pas, corrélation %.4f'
              % (slope, sxy / (sxx * syy) ** 0.5))
    print('premières mesures (dac, mV) :',
          ' '.join('%d:%.0f' % (dac[n], mv[n]) for n in range(16)))
    if fir:
        diff = [y - r for y, r in zip(fir, ref)]
        print('écart GA144 - calcul PC : %.2f .. %.2f (en 1/8 de comptage)'
              % (min(diff), max(diff)))
        print('amplitudes (mV, échantillons 64 à 255) :  entrée   sortie    gain')
        for period in (64, 8):
            a_in, a_out = amplitude(mv, period), amplitude(fir_mv, period)
            print('  période %-3d %31.1f %8.1f %7.3f'
                  % (period, a_in, a_out, a_out / a_in))
    print('écrit', csv_path)

    try:
        import matplotlib
        matplotlib.use('Agg')
        import matplotlib.pyplot as plt
    except ImportError:
        return
    fig, (a, b) = plt.subplots(2, 1, sharex=True, figsize=(11, 6))
    a.plot(dac)
    a.set_ylabel('DAC (pas)')
    b.plot(mv, label='entrée')
    if fir:
        b.plot(fir_mv, label='sortie FIR')
        b.legend()
    b.set_ylabel('617.ai (mV)')
    b.set_xlabel('échantillon')
    fig.tight_layout()
    fig.savefig(png_path, dpi=100)
    print('écrit', png_path)


if __name__ == '__main__':
    main()
