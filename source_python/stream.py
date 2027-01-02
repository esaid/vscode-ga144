#!/usr/bin/env python3
"""Stream a sound to the GA144 and play it on the PCM5102A (examples/stream.ga).

  python source_python/stream.py COM14 file.mp3 [--start S] [--seconds S]
         [--peak DB] [--stereo]

46875 Hz, 4 bit ADPCM : mono (about 35 kB/s at 460800 baud), or stereo with
--stereo (70 kB/s at 921600 baud ; examples/stream_s.ga is written from
stream.ga). --peak : level in dBFS, default -18 (a slight saturation was heard at -12). The length is not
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
FRAME_RATE = 46890             # frames played per second (6.002 MHz clock)
SILENCE = 0x8080
MARK = 0x20000                 # end of a block


def stereo_source(source):
    """stream.ga with one decoder state per channel and two samples per frame."""
    for old, new in (
            ('get dup chan  chan', 'get chan  get chan'),
            ('east b!  0\n: run ( i - i )', 'east b!  0 0\n: run ( j i - i j )'),
            ('dup - 96 . + -if drop drop 95 dup then drop\n    run ;',
             'dup - 96 . + -if drop drop 95 dup then drop\n'
             '    over push push drop pop pop  run ;'),
            ('east b!  0\n: run ( v - v )', 'east b!  0 0\n: run ( w v - v w )'),
            ('dup 0xFFFF and !b\n    run ;',
             'dup 0xFFFF and !b\n    over push push drop pop pop  run ;')):
        assert source.count(old) == 1, old
        source = source.replace(old, new)
    return source


def main():
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('port')
    p.add_argument('file')
    p.add_argument('--start', type=float, default=0)
    p.add_argument('--seconds', type=float)
    p.add_argument('--peak', type=float, default=-18)
    p.add_argument('--stereo', action='store_true')
    args = p.parse_args()
    args.mono = not args.stereo
    baud = 921600 if args.stereo else ga144_terminal.BAUD
    word_rate = FRAME_RATE / (2 if args.stereo else 4)

    x = np.round(sramplay.prepare(args, max_samples=1 << 30)).astype(int)
    print('%.1f s of sound, encoding...' % (len(x) / sramplay.RATE), flush=True)
    words = adpcm.encode_stereo(x) if args.stereo else adpcm.encode(x[:, 0])
    words += [SILENCE] * (-len(words) % BLOCK)

    examples = os.path.join(ROOT, 'examples')
    gaparser2 = os.path.join(ROOT, 'ga144_script',
                             'windows' if os.name == 'nt' else 'linux',
                             'gaparser2.exe' if os.name == 'nt' else 'gaparser2')
    name = 'stream'
    if args.stereo:
        name = 'stream_s'
        with open(os.path.join(examples, 'stream.ga'), encoding='utf-8') as f:
            source = f.read()
        with open(os.path.join(examples, name + '.ga'), 'w', encoding='utf-8') as f:
            f.write(stereo_source(source))
    subprocess.run([gaparser2, '-dl', os.path.join(ROOT, 'Libraries') + os.sep,
                    '-d', examples + os.sep, '-f', name + '.ga'],
                   check=True, stdout=subprocess.DEVNULL)
    ga_file = os.path.join(examples, name + '_.ga')
    chips = ga144_terminal.compile_file(ga_file, baud)     # only once per process

    def start():
        port = ga144_terminal.boot(args.port, ga_file, chips=chips, speed=baud)
        time.sleep(0.5)
        port.timeout = 3
        port.reset_input_buffer()
        return port

    def send(port, first):
        port.write(b''.join(map(ga144_terminal.encode18,
                                words[first:first + BLOCK] + [MARK])))
        return port.read(4)

    for attempt in range(1, 4):                 # the first block may get no answer
        port = start()
        answer = send(port, 0)
        if len(answer) == 4:
            break
        print('attempt %d : no answer (%s)' % (attempt, answer.hex(' ')), flush=True)
        port.close()
    else:
        sys.exit('the chip does not answer')
    sent, fill, started, shown = 0, 0, None, 0
    lowest = None
    try:
        for first in range(0, len(words), BLOCK):
            if fill > TARGET:
                time.sleep((fill - TARGET) / word_rate)
            if first:
                answer = send(port, first)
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
        time.sleep(fill / word_rate + 0.5)
    except KeyboardInterrupt:
        pass
    port.close()


if __name__ == '__main__':
    main()
