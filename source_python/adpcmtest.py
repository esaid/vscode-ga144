#!/usr/bin/env python3
"""Compare the ADPCM decoder of the chip (examples/adpcmtest.ga) with the model
of adpcm.py.

  python source_python/adpcmtest.py COM14 [--words N]

Half of the words are the code of a sweeping tone, half are random (they push
the decoder to its limits)."""
import argparse
import math
import os
import random
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path[:0] = [ROOT, HERE]
import adpcm  # noqa: E402
import ga144_terminal  # noqa: E402


def main():
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('port')
    p.add_argument('--words', type=int, default=500)
    args = p.parse_args()

    n = args.words // 2
    tone = [int(20000 * math.sin(i * i / 3000)) for i in range(4 * n)]
    random.seed(1)
    words = adpcm.encode(tone) + [random.getrandbits(16) for _ in range(args.words - n)]
    expected = [v & 0xFFFF for v in adpcm.decode(words)]

    examples = os.path.join(ROOT, 'examples')
    gaparser2 = os.path.join(ROOT, 'ga144_script',
                             'windows' if os.name == 'nt' else 'linux',
                             'gaparser2.exe' if os.name == 'nt' else 'gaparser2')
    subprocess.run([gaparser2, '-dl', os.path.join(ROOT, 'Libraries') + os.sep,
                    '-d', examples + os.sep, '-f', 'adpcmtest.ga'],
                   check=True, stdout=subprocess.DEVNULL)
    port = ga144_terminal.boot(args.port, os.path.join(examples, 'adpcmtest_.ga'))
    port.timeout = 1
    port.reset_input_buffer()
    got = []
    for word in words:
        port.write(ga144_terminal.encode18(word))
        answer = port.read(16)          # 4 packets : type, value on 3 bytes
        if len(answer) != 16:
            print('no answer after %d samples (%d bytes : %s)'
                  % (len(got), len(answer), answer.hex(' ')))
            break
        got += [answer[i + 1] | answer[i + 2] << 8 | (answer[i + 3] & 3) << 16
                for i in range(0, 16, 4)]
    port.close()
    wrong = [i for i, (a, b) in enumerate(zip(got, expected)) if a != b]
    print('%d samples compared, %d wrong' % (len(got), len(wrong)))
    for i in wrong[:8]:
        print('  sample %d (word 0x%04X) : chip %d, model %d'
              % (i, words[i // 4], got[i], expected[i]))
    sys.exit(0 if not wrong and len(got) == len(expected) else 1)


if __name__ == '__main__':
    main()
