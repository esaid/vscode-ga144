#!/usr/bin/env python3
"""Level of the INMP441 microphone read by examples/i2smic.ga.

  python ga144_inmp441.py COM12 examples/i2smic_.ga
  python ga144_inmp441.py COM12 examples/i2smic_.ga --count 20
  python ga144_inmp441.py COM12 examples/i2smic_.ga --ga-tools DIR

Pre-compile examples/i2smic.ga first. Quit with Ctrl+C.
"""
import argparse
import math
import sys
import time

import ga144_terminal as terminal

MARKER = 0x15555
BLOCK = 4096  # samples between two lines
FULL = 1 << 17  # full scale of an 18 bit sample


def signed(word):
    return word - 0x40000 if word & 0x20000 else word


class View:
    """Collects marker, min/2, max/2, raw sample, then returns the line."""

    def __init__(self):
        self.frame = None
        self.last = None

    def feed(self, word):
        if self.frame is None:
            if word == MARKER:
                self.frame = []
            return None
        self.frame.append(signed(word))
        if len(self.frame) < 3:
            return None
        low, high, sample = self.frame
        self.frame = None
        low, high = 2 * low, 2 * high
        peak = (high - low) // 2  # without the slow offset
        offset = (high + low) // 2
        now = time.time()
        rate = ''
        if self.last is not None and now > self.last:
            rate = '  %5.0f éch/s' % (BLOCK / (now - self.last))
        self.last = now
        if peak == 0:
            return 'valeur constante %d : aucun signal%s' % (offset, rate)
        dbfs = 20 * math.log10(peak / FULL)
        bar = '#' * max(0, int((dbfs + 80) / 2))
        return 'amplitude %6d  %6.1f dBFS  décalage %7d  %-40s%s' % (
            peak, dbfs, offset, bar, rate)


def listen(port, count):
    """Print the levels, return False if nothing arrives."""
    decoder = terminal.Decoder()
    view, done, last = View(), 0, time.time()
    while count == 0 or done < count:
        for byte in port.read(1):
            text = decoder.feed(byte)
            if text is None or not text.isdigit():
                continue
            last = time.time()
            out = view.feed(int(text))
            if out is not None:
                print(out, flush=True)
                done += 1
        if time.time() - last > 4:
            return False
    return True


def main():
    parser = argparse.ArgumentParser(description='Niveau du micro INMP441')
    parser.add_argument('port')
    parser.add_argument('ga_file')
    parser.add_argument('--count', type=int, default=0,
                        help='nombre de lignes (0 = sans fin)')
    parser.add_argument('--ga-tools', help='dossier qui contient ga_tools')
    args = parser.parse_args()
    if args.ga_tools:
        sys.path.insert(0, args.ga_tools)
    chips = terminal.compile_file(args.ga_file)
    try:
        for _ in range(4):  # the serial boot sometimes fails
            port = terminal.boot(args.port, None, chips)
            try:
                if listen(port, args.count):
                    return
            finally:
                port.close()
            print('rien reçu, nouveau démarrage', flush=True)
        sys.exit('Aucune donnée reçue du GA144.')
    except KeyboardInterrupt:
        pass


if __name__ == '__main__':
    main()
