#!/usr/bin/env python3
"""Stream a sound to the GA144 and play it on the PCM5102A (examples/stream.ga).

  python source_python/stream.py COM14 file.mp3 [--start S] [--seconds S]
         [--peak DB]

Mono, 46875 Hz, 4 bit ADPCM (about 35 kB/s at 460800 baud). The length is not
limited by the SRAM : the chip tells how full its buffer is after each block.
Other formats than WAV need ffmpeg."""
import argparse
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path[:0] = [ROOT, HERE]
import numpy as np  # noqa: E402

import adpcm  # noqa: E402
import ga144_terminal  # noqa: E402
import sramplay  # noqa: E402

BLOCK = 4096                   # words, as in stream.ga
TARGET = 45000                 # words kept in the SRAM (65536 at most)
WORD_RATE = 46890 / 4          # words played per second (6.002 MHz clock)
SILENCE = 0x8080
MARK = 0x20000                 # end of a block


def main():
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('port')
    p.add_argument('file')
    p.add_argument('--start', type=float, default=0)
    p.add_argument('--seconds', type=float)
    p.add_argument('--peak', type=float, default=-12)
    args = p.parse_args()
    args.mono = True

    x = sramplay.prepare(args, max_samples=1 << 30)[:, 0]
    print('%.1f s of sound, encoding...' % (len(x) / sramplay.RATE), flush=True)
    words = adpcm.encode(np.round(x).astype(int))
    words += [SILENCE] * (-len(words) % BLOCK)

    examples = os.path.join(ROOT, 'examples')
    gaparser2 = os.path.join(ROOT, 'ga144_script',
                             'windows' if os.name == 'nt' else 'linux',
                             'gaparser2.exe' if os.name == 'nt' else 'gaparser2')
    subprocess.run([gaparser2, '-dl', os.path.join(ROOT, 'Libraries') + os.sep,
                    '-d', examples + os.sep, '-f', 'stream.ga'],
                   check=True, stdout=subprocess.DEVNULL)
    port = ga144_terminal.boot(args.port, os.path.join(examples, 'stream_.ga'))
    time.sleep(0.5)
    port.timeout = 3
    port.reset_input_buffer()

    sent, fill, started, shown = 0, 0, None, 0
    lowest = None
    try:
        for first in range(0, len(words), BLOCK):
            if fill > TARGET:
                time.sleep((fill - TARGET) / WORD_RATE)
            port.write(b''.join(map(ga144_terminal.encode18,
                                    words[first:first + BLOCK] + [MARK])))
            answer = port.read(4)
            if len(answer) != 4:
                sys.exit('no answer after block %d (%s)' % (first // BLOCK, answer.hex(' ')))
            fill = answer[1] | answer[2] << 8 | (answer[3] & 3) << 16
            sent += BLOCK
            now = time.time()
            if started is None:                     # the sound starts now
                started = now
                continue
            if sent > 4 * BLOCK:
                lowest = fill if lowest is None else min(lowest, fill)
            if now - shown > 5:
                shown = now
                print('%5.1f s : %6d words in the SRAM, %.0f words/s played'
                      % (now - started, fill,
                         (sent - fill) / max(now - started, 0.1)), flush=True)
        now = time.time()
        print('all sent ; lowest level %s words' % lowest, flush=True)
        time.sleep(fill / WORD_RATE + 0.5)
    except KeyboardInterrupt:
        pass
    port.close()


if __name__ == '__main__':
    main()
