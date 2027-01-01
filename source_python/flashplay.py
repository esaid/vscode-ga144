#!/usr/bin/env python3
"""Write audio and its player in the SPI flash: the kit then plays it alone.

  python source_python/flashplay.py COM14 file.mp3 [--start S] [--seconds S]
         [--peak DB] [--mono]

J26 in to write, then J26 out and reset (or power the kit): the sound plays in a
loop. The whole file is taken: 80 s in stereo, 160 s with --mono on a 16 MB
flash (the kit of examples/flashplay.ga). Other formats than WAV need ffmpeg.
The sound is at 1 MB, the player at address 0: what was there is erased."""
import argparse
import os
import subprocess
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path[:0] = [ROOT, HERE]
import ga144_flash  # noqa: E402
import sramplay  # noqa: E402

AUDIO = 0x100000


def main():
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('port')
    p.add_argument('file')
    p.add_argument('--start', type=float, default=0)
    p.add_argument('--seconds', type=float)
    p.add_argument('--peak', type=float, default=-12)
    p.add_argument('--mono', action='store_true')
    args = p.parse_args()

    x = sramplay.prepare(args, max_samples=(15 * (1 << 20) - 2) // 2)
    words = np.clip(np.round(x.ravel()), -32767, 32767).astype(np.int16)
    data = words.astype('>i2').tobytes() + b'\x80\x00'

    examples = os.path.join(ROOT, 'examples')
    name = 'flashplay'
    if args.mono:
        name = 'flashplay_m'
        with open(os.path.join(examples, 'flashplay.ga'), encoding='utf-8') as f:
            source = f.read()
        assert 'get chan  get chan' in source
        with open(os.path.join(examples, name + '.ga'), 'w', encoding='utf-8') as f:
            f.write(source.replace('get chan  get chan', 'get dup chan  chan'))
    windows = os.name == 'nt'
    subprocess.run([os.path.join(ROOT, 'ga144_script', 'windows' if windows else 'linux',
                                 'gaparser2.exe' if windows else 'gaparser2'),
                    '-dl', os.path.join(ROOT, 'Libraries') + os.sep,
                    '-d', examples + os.sep, '-f', name + '.ga'],
                   check=True, stdout=subprocess.DEVNULL)

    seconds = len(x) / sramplay.RATE
    print('%.1f s of %s sound, %d bytes' % (seconds, 'mono' if args.mono else 'stereo',
                                            len(data)), flush=True)
    bridge = ga144_flash.Bridge(ga144_flash.load_ga_tools([]), args.port)
    try:
        if bridge.size < AUDIO + len(data):
            sys.exit('the flash is too small')
        bridge.unprotect()
        print('erasing...', flush=True)
        bridge.erase(len(data), AUDIO)
        print('writing...', flush=True)
        bridge.program(data, AUDIO)
        if bridge.verify(data, AUDIO) is not None:
            sys.exit('verify FAILED')
        print('sound written and verified', flush=True)
    finally:
        bridge.port.close()
    # another process: ga_tools compiles only one program
    subprocess.run([sys.executable, os.path.join(ROOT, 'ga144_flash.py'), args.port,
                    'write', os.path.join(examples, name + '_.ga')], check=True)
    print('done: remove J26 and reset the kit')


if __name__ == '__main__':
    main()
