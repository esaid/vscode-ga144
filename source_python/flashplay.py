#!/usr/bin/env python3
"""Write audio and its player in the SPI flash: the kit then plays it alone.

  python source_python/flashplay.py COM14 file.mp3 [--start S] [--seconds S]
         [--peak DB] [--mono] [--pcm]

J26 in to write, then J26 out and reset (or power the kit): the sound plays in a
loop. The sound is compressed in 4 bit ADPCM (examples/flashadpcm.ga): up to
5 min 30 in stereo, 11 min with --mono on a 16 MB flash, default level -18 dBFS.
--pcm stores 16 bit samples (examples/flashplay.ga): 80 s in stereo, 160 s in
mono, default level -12 dBFS. Other formats than WAV need ffmpeg.
The sound is at 1 MB, the player at address 0: what was there is erased."""
import argparse
import os
import subprocess
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path[:0] = [ROOT, HERE]
import adpcm  # noqa: E402
import ga144_flash  # noqa: E402
import sramplay  # noqa: E402
import stream  # noqa: E402

AUDIO = 0x100000


def main():
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('port')
    p.add_argument('file')
    p.add_argument('--start', type=float, default=0)
    p.add_argument('--seconds', type=float)
    p.add_argument('--peak', type=float)
    p.add_argument('--mono', action='store_true')
    p.add_argument('--pcm', action='store_true')
    args = p.parse_args()
    if args.peak is None:
        args.peak = -12 if args.pcm else -18

    room = 15 * (1 << 20) - 2                # bytes, the end mark excluded
    examples = os.path.join(ROOT, 'examples')
    if args.pcm:
        x = sramplay.prepare(args, max_samples=room // 2)
        words = np.clip(np.round(x.ravel()), -32767, 32767).astype(np.int16)
        data = words.astype('>i2').tobytes() + b'\x80\x00'
    else:
        silence = sramplay.RATE // 5       # the decoder comes back to 0 before the loop
        x = np.round(sramplay.prepare(args, max_samples=room // 2 * 4
                                      - 2 * (silence + 4))).astype(int)
        x = np.concatenate([x, np.zeros((silence, x.shape[1]), int)])
        print('encoding...', flush=True)
        words = (adpcm.encode(x[:, 0], adpcm.not_ffff) if args.mono
                 else adpcm.encode_stereo(x, no_ffff=True))
        assert 0xFFFF not in words
        data = np.array(words, dtype='>u2').tobytes() + b'\xff\xff'

    name = 'flashplay' if args.pcm else 'flashadpcm'
    source = None
    if args.pcm and args.mono:
        with open(os.path.join(examples, name + '.ga'), encoding='utf-8') as f:
            source = f.read()
        assert 'get chan  get chan' in source
        source, name = source.replace('get chan  get chan', 'get dup chan  chan'), name + '_m'
    elif not args.pcm and not args.mono:
        with open(os.path.join(examples, name + '.ga'), encoding='utf-8') as f:
            source, name = stream.stereo_source(f.read()), name + '_s'
    if source:
        with open(os.path.join(examples, name + '.ga'), 'w', encoding='utf-8') as f:
            f.write(source)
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
