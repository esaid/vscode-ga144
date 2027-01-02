#!/usr/bin/env python3
"""Stage 2 of the MP3 decoder : IMDCT, window and overlap-add, frequency
inversion.

  imdct_float : reference, the formulas of ISO 11172-3
  imdct_int   : 18 bit integers, the model the GA144 program must match

Test signal : a forward MDCT (the encoder side) of the subband samples of a
real song ; the inverse must give them back.

usage : python imdct.py song.mp3 [--seconds 5]     (needs numpy and ffmpeg)
"""
import argparse

import numpy as np

import synth

ONE = 131071                     # 1.0 in Q17, the largest value which fits
HALF = 1 << 16                   # added to the 36 bit sum : rounds for free


def q17(x):
    return np.clip(np.round(x * 131072), -ONE, ONE).astype(np.int64)


# long block : 36 outputs from 18 inputs, only 18 are different
#   y[17 - p] = -y[p]  (p < 18)      y[53 - p] = y[p]  (p >= 18)
p36, m18 = np.arange(36), np.arange(18)
COS36 = np.cos(np.pi / 72 * np.outer(2 * p36 + 19, 2 * m18 + 1))
UNIQUE = list(range(9)) + list(range(18, 27))
UNFOLD = [(p, 1) if p < 9 else (17 - p, -1) for p in range(18)]
UNFOLD = [(i, s) for i, s in UNFOLD]
UNFOLD += [(9 + p - 18, 1) if p < 27 else (9 + 53 - p - 18, 1) for p in range(18, 36)]
U_IDX = np.array([i for i, _ in UNFOLD])
U_SGN = np.array([s for _, s in UNFOLD])

# short block : three 12 point transforms of 6 inputs
p12, m6 = np.arange(12), np.arange(6)
COS12 = np.cos(np.pi / 24 * np.outer(2 * p12 + 7, 2 * m6 + 1))
# only 6 of the 12 outputs are different : y[5 - p] = -y[p], y[17 - p] = y[p]
UNIQUE12 = [0, 1, 2, 6, 7, 8]
U12_IDX = np.array([0, 1, 2, 2, 1, 0, 3, 4, 5, 5, 4, 3])
U12_SGN = np.array([1, 1, 1, -1, -1, -1, 1, 1, 1, 1, 1, 1])


def windows():
    long_sine = np.sin(np.pi / 36 * (p36 + 0.5))
    short_sine = np.sin(np.pi / 12 * (p12 + 0.5))
    normal = long_sine
    start = np.concatenate([long_sine[:18], np.ones(6), short_sine[6:], np.zeros(6)])
    stop = np.concatenate([np.zeros(6), short_sine[:6], np.ones(6), long_sine[18:]])
    return {0: normal, 1: start, 3: stop}, short_sine


WIN, WIN12 = windows()


def block36(x, bt, integer):
    """18 spectral values -> 36 windowed samples."""
    if bt != 2:
        if integer:
            y = (q17(COS36[UNIQUE]) @ x + HALF) >> 17      # 18 x 18 products
            return (y[U_IDX] * U_SGN * q17(WIN[bt]) + HALF) >> 17
        return (COS36 @ x) * WIN[bt]
    out = np.zeros(36, dtype=np.int64 if integer else float)
    for w in range(3):
        if integer:
            y = (q17(COS12[UNIQUE12]) @ x[w::3] + HALF) >> 17
            y = y[U12_IDX] * U12_SGN
            out[6 * w + 6:6 * w + 18] += (y * q17(WIN12) + HALF) >> 17
        else:
            out[6 * w + 6:6 * w + 18] += (COS12 @ x[w::3]) * WIN12
    return out


def granule(spectrum, types, store, integer):
    """spectrum : (32, 18) after alias reduction -> (18, 32) subband samples.
    store : (32, 18) overlap of the previous granule, updated."""
    out = np.empty((32, 18), dtype=np.int64 if integer else float)
    for sb in range(32):
        raw = block36(spectrum[sb], types[sb], integer)
        out[sb] = raw[:18] + store[sb]
        store[sb] = raw[18:]
    out[1::2, 1::2] = -out[1::2, 1::2]                     # frequency inversion
    return out.T


def forward(sb):
    """(steps, 32) subband samples -> (granules, 32, 18) spectra, long blocks."""
    n = len(sb) // 18
    s = sb[:n * 18].reshape(n, 18, 32).transpose(0, 2, 1).copy()
    s[:, 1::2, 1::2] = -s[:, 1::2, 1::2]
    prev = np.concatenate([np.zeros((1, 32, 18)), s[:-1]])
    z = np.concatenate([prev, s], axis=2) * WIN[0]
    return z @ COS36 / 9


def snr(ref, got):
    return 10 * np.log10((ref ** 2).sum() / max(((got - ref) ** 2).sum(), 1e-30))


def run(spectra, types, integer):
    store = np.zeros((32, 18), dtype=np.int64 if integer else float)
    out, peak = [], 0
    for x, t in zip(spectra, types):
        out.append(granule(x, t, store, integer))
        if integer:
            peak = max(peak, synth.check18(out[-1]), synth.check18(store))
    return np.concatenate(out), peak


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("file")
    ap.add_argument("--start", type=float, default=20)
    ap.add_argument("--seconds", type=float, default=5)
    a = ap.parse_args()
    pcm = np.clip(synth.load(a.file, a.start, a.seconds)[0], -1, 1)
    sb = synth.analysis(pcm)
    spectra = forward(sb)
    n = len(spectra)
    ints = np.round(spectra * synth.SB_ONE).astype(np.int64)
    normal = np.zeros((n, 32), dtype=int)
    ref, _ = run(spectra, normal, False)
    # the first granule of overlap is missing : one granule of delay
    print("float : reconstruction of the subbands  %.1f dB" % snr(sb[:(n - 1) * 18], ref[18:]))
    got, peak = run(ints, normal, True)
    print("long  : integer vs float  %.1f dB   largest value %d, input %d (limit 131071)"
          % (snr(ref * synth.SB_ONE, got), peak, np.abs(ints).max()))
    mixed = np.random.default_rng(1).choice([0, 1, 2, 3], size=(n, 1)).repeat(32, axis=1)
    ref, _ = run(spectra, mixed, False)
    got, peak = run(ints, mixed, True)
    print("all block types : integer vs float  %.1f dB" % snr(ref * synth.SB_ONE, got))


if __name__ == "__main__":
    main()
