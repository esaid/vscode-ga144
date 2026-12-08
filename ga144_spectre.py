#!/usr/bin/env python3
"""Display of the 8 band spectrum analyzer examples/spectre.ga (INMP441).

  python ga144_spectre.py COM12 examples/spectre_.ga
  python ga144_spectre.py COM12 examples/spectre_.ga --count 50
  python ga144_spectre.py COM12 examples/spectre_.ga --ga-tools DIR

Pre-compile examples/spectre.ga first. Quit with Ctrl+C.
"""
import argparse
import math
import os
import sys
import time

import ga144_terminal as terminal

MARKER = 0x15555
BANDS = (125, 220, 380, 650, 1100, 1900, 3200, 5500)  # Hz
GAINS = (8, 4, 2, 1, 1, 1, 1, 1)  # internal gains of spectre.ga
FULL = 1 << 16  # full scale of the halved samples
BOTTOM, WIDTH = -66.0, 50  # left end of the bars in dB, width in characters


class View:
    """Collects marker and 8 levels, then returns the picture."""

    def __init__(self):
        self.frame = None
        if os.name == 'nt':
            os.system('')  # enables the cursor codes of the Windows console
        self.first = True

    def feed(self, word):
        if word == MARKER:
            self.frame = []
            return None
        if self.frame is None:
            return None
        self.frame.append(word)
        if len(self.frame) < len(BANDS):
            return None
        frame, self.frame = self.frame, None
        lines = ['\033[2J\033[H' if self.first else '\033[H']
        self.first = False
        for hz, gain, level in zip(BANDS, GAINS, frame):
            db = 20 * math.log10(max(level, 1) / gain / FULL)
            size = max(0, min(WIDTH, int((db - BOTTOM) * WIDTH / -BOTTOM)))
            lines.append('%5d Hz |%-*s| %4.0f dB\n' % (hz, WIDTH, '#' * size, db))
        return ''.join(lines)


def listen(port, count):
    """Show the frames, return False if nothing arrives."""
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
                print(out, end='', flush=True)
                done += 1
        if time.time() - last > 4:
            return False
    return True


def main():
    parser = argparse.ArgumentParser(description='Analyseur de spectre 8 bandes')
    parser.add_argument('port')
    parser.add_argument('ga_file')
    parser.add_argument('--count', type=int, default=0,
                        help='nombre de trames (0 = sans fin)')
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
