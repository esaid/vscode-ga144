#!/usr/bin/env python3
"""4 bit ADPCM for the streaming player : encoder, and integer model of the
decoder that runs in the GA144.

  python source_python/adpcm.py file.mp3 [--out decoded.wav]

Like IMA ADPCM, but the step table holds only one octave (8 words, it fits in a
node) : step = BASE[i & 7] >> (11 - (i >> 3)), i = 0..95.
A word of the stream holds 4 samples (16 bits), the first one in bits 12..15."""
import argparse
import os
import sys
import wave

import numpy as np

BASE = [round(16384 * 2 ** (k / 8)) for k in range(8)]
ADJUST = [-1, -1, -1, -1, 2, 4, 6, 8]
MAX_INDEX = 95


def step_of(index):
    return BASE[index & 7] >> (11 - (index >> 3))


def decode_code(code, value, index):
    """One sample : (4 bit code, previous value, index) -> (value, index)."""
    step = step_of(index)
    diff = step >> 3
    if code & 4:
        diff += step
    if code & 2:
        diff += step >> 1
    if code & 1:
        diff += step >> 2
    value = value - diff if code & 8 else value + diff
    value = max(-32768, min(32767, value))
    index = max(0, min(MAX_INDEX, index + ADJUST[code & 7]))
    return value, index


def encode(samples):
    """Integers (-32768..32767) -> words of 4 codes."""
    value, index = 0, 0
    codes = []
    for s in samples:
        delta = int(s) - value
        code = 8 if delta < 0 else 0
        code |= min(7, abs(delta) * 4 // step_of(index))
        value, index = decode_code(code, value, index)
        codes.append(code)
    codes += [0] * (-len(codes) % 4)
    return [codes[i] << 12 | codes[i + 1] << 8 | codes[i + 2] << 4 | codes[i + 3]
            for i in range(0, len(codes), 4)]


def decode(words):
    value, index = 0, 0
    out = []
    for word in words:
        for shift in (12, 8, 4, 0):
            value, index = decode_code(word >> shift & 15, value, index)
            out.append(value)
    return out


def _codes(words):
    return [word >> shift & 15 for word in words for shift in (12, 8, 4, 0)]


def _words(codes):
    return [codes[i] << 12 | codes[i + 1] << 8 | codes[i + 2] << 4 | codes[i + 3]
            for i in range(0, len(codes), 4)]


def encode_stereo(frames):
    """Rows (left, right) -> words of codes left, right, left, right."""
    n = len(frames) + len(frames) % 2
    channels = [_codes(encode([f[c] for f in frames] + [0] * (n - len(frames))))[:n]
                for c in (0, 1)]
    return _words([code for pair in zip(*channels) for code in pair])


def decode_stereo(words):
    """Samples left, right, left, right..."""
    state = [(0, 0), (0, 0)]
    out = []
    for i, code in enumerate(_codes(words)):
        state[i % 2] = decode_code(code, *state[i % 2])
        out.append(state[i % 2][0])
    return out


def main():
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('file')
    p.add_argument('--out', help='write the decoded sound to this WAV file')
    p.add_argument('--peak', type=float, default=-12)
    args = p.parse_args()

    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import sramplay
    args.start, args.seconds, args.mono = 0, None, True
    x = np.round(sramplay.prepare(args, max_samples=1 << 30)[:, 0]).astype(int)
    y = np.array(decode(encode(x)))[:len(x)]
    noise = (x - y).astype(float)
    print('%.1f s, signal / noise : %.1f dB' %
          (len(x) / sramplay.RATE, 10 * np.log10((x.astype(float) ** 2).sum() / (noise ** 2).sum())))
    if args.out:
        with wave.open(args.out, 'wb') as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(sramplay.RATE)
            w.writeframes(y.astype('<i2').tobytes())


if __name__ == '__main__':
    main()
