#!/usr/bin/env python3
"""Load a clip into the SRAM and play it on the PCM5102A (examples/sramplay.ga).

  python source_python/sramplay.py COM14 file.wav [--start S] [--seconds S]
         [--peak DB] [--mono] [--baud N] [--keep S]

The file is resampled to 46875 Hz and normalised to --peak dBFS (default -12).
The SRAM holds 11 s in stereo, 22 s with --mono. Other formats than WAV need
ffmpeg.
--keep : seconds during which the port stays open (default 3600)."""
import argparse
import os
import shutil
import subprocess
import sys
import time
import wave

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import ga144_terminal  # noqa: E402

RATE = 46875
MAX_SAMPLES = 1024 * 1024 - 1      # one word is the end mark


def read_wav(path):
    """Float samples (frames, 2) and the sample rate."""
    with wave.open(path) as w:
        channels, width, rate = w.getnchannels(), w.getsampwidth(), w.getframerate()
        raw = w.readframes(w.getnframes())
    if width == 1:
        x = (np.frombuffer(raw, np.uint8).astype(float) - 128) / 128
    elif width == 3:
        b = np.frombuffer(raw, np.uint8).reshape(-1, 3).astype(np.int32)
        v = b[:, 0] | b[:, 1] << 8 | b[:, 2] << 16
        x = (v - ((v & 0x800000) << 1)) / 2.0 ** 23
    else:
        x = np.frombuffer(raw, '<i%d' % width).astype(float) / 2.0 ** (8 * width - 1)
    x = x.reshape(-1, channels)
    return x[:, [0, min(1, channels - 1)]], rate


def read_audio(path):
    if path.lower().endswith('.wav'):
        return read_wav(path)
    if not shutil.which('ffmpeg'):
        sys.exit('ffmpeg is needed for this format, or give a WAV file')
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', path, '-ac', '2', '-ar',
                          str(RATE), '-f', 's16le', '-'], check=True,
                         stdout=subprocess.PIPE).stdout
    return np.frombuffer(raw, '<i2').reshape(-1, 2).astype(float) / 32768, RATE


def resample(x, rate, out_rate=RATE, half=16):
    """Windowed sinc interpolation."""
    if rate == out_rate:
        return x
    n = int(len(x) * out_rate / rate)
    cut = min(1.0, out_rate / rate)
    reach = int(np.ceil(half / cut))
    padded = np.concatenate([np.zeros(reach), x, np.zeros(reach + 1)])
    out = np.empty(n)
    k = np.arange(-reach + 1, reach + 1)
    for first in range(0, n, 65536):
        t = np.arange(first, min(first + 65536, n)) * rate / out_rate
        i = t.astype(int)
        d = (t - i)[:, None] - k
        h = cut * np.sinc(cut * d) * (0.5 + 0.5 * np.cos(np.pi * d / reach))
        out[first:first + len(t)] = (padded[i[:, None] + k + reach] * h).sum(axis=1)
    return out


def prepare(args, max_samples=MAX_SAMPLES):
    """Samples (frames, 1 or 2) at RATE, normalised, values -32767..32767."""
    x, rate = read_audio(args.file)
    x = x[int(args.start * rate):]
    if args.seconds:
        x = x[:int(args.seconds * rate)]
    if args.mono:
        x = x.mean(axis=1, keepdims=True)
    frames = max_samples // x.shape[1]
    x = x[:int(frames * rate / RATE) + 1]
    x = np.stack([resample(c, rate)[:frames] for c in x.T], axis=1)
    if not len(x) or not np.abs(x).max():
        sys.exit('nothing to play (empty or silent)')
    x = x - x.mean(axis=0)
    x *= 32767 * 10 ** (min(args.peak, 0) / 20) / np.abs(x).max()
    fade = min(len(x) // 2, 480)            # 10 ms, no click at the loop
    x[:fade] *= np.linspace(0, 1, fade)[:, None]
    x[-fade:] *= np.linspace(1, 0, fade)[:, None]
    return x


def main():
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('port')
    p.add_argument('file')
    p.add_argument('--start', type=float, default=0)
    p.add_argument('--seconds', type=float)
    p.add_argument('--peak', type=float, default=-12)
    p.add_argument('--mono', action='store_true')
    p.add_argument('--baud', type=int, default=ga144_terminal.BAUD)
    p.add_argument('--keep', type=float, default=3600)
    args = p.parse_args()

    x = prepare(args)
    words = (np.clip(np.round(x.ravel()), -32767, 32767).astype(np.int32) & 0xFFFF).tolist()
    words += [0x8000, 0x20000]
    data = b''.join(map(ga144_terminal.encode18, words))
    expected = sum(words[:-1]) & 0x3FFFF

    examples = os.path.join(ROOT, 'examples')
    name = 'sramplay'
    if args.mono:
        name = 'sramplay_m'
        with open(os.path.join(examples, 'sramplay.ga'), encoding='utf-8') as f:
            source = f.read()
        assert 'get chan  get chan' in source
        with open(os.path.join(examples, name + '.ga'), 'w', encoding='utf-8') as f:
            f.write(source.replace('get chan  get chan', 'get dup chan  chan'))
    gaparser2 = os.path.join(ROOT, 'ga144_script',
                             'windows' if os.name == 'nt' else 'linux',
                             'gaparser2.exe' if os.name == 'nt' else 'gaparser2')
    subprocess.run([gaparser2, '-dl', os.path.join(ROOT, 'Libraries') + os.sep,
                    '-d', examples + os.sep, '-f', name + '.ga'],
                   check=True, stdout=subprocess.DEVNULL)
    ga_file = os.path.join(examples, name + '_.ga')
    chips = ga144_terminal.compile_file(ga_file)   # only once per process
    for attempt in range(1, 4):
        port = ga144_terminal.boot(args.port, ga_file, chips=chips)
        time.sleep(0.3)
        print(('mono' if args.mono else 'stereo') + ' : %.1f s of sound, sending %d bytes at %d baud'
              % (len(x) / RATE, len(data), args.baud), flush=True)
        port.baudrate = args.baud
        started = time.time()
        port.write(data)
        port.flush()
        port.baudrate = ga144_terminal.BAUD     # the answer uses the boot bit time
        port.timeout = 1
        answer = b''
        limit = time.time() + len(data) * 10 / args.baud + 5
        while len(answer) < 4 and time.time() < limit:
            answer += port.read(4 - len(answer))
        got = (answer[1] | answer[2] << 8 | (answer[3] & 3) << 16) if len(answer) == 4 else None
        if got == expected:
            break
        print('attempt %d : load error (sum %s, expected %d)' % (attempt, got, expected),
              flush=True)
        port.close()
    else:
        sys.exit('the load failed 3 times')
    print('loaded in %.0f s, sum correct : playing in a loop' % (time.time() - started),
          flush=True)
    try:
        time.sleep(args.keep)
    except KeyboardInterrupt:
        pass
    port.close()


if __name__ == '__main__':
    main()
