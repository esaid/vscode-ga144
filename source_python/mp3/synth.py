#!/usr/bin/env python3
"""Stage 1 of the MP3 decoder : the polyphase synthesis filterbank.

Two versions of the same computation :
  synth_float : reference, as in ISO 11172-3
  synth_int   : 18 bit integers only, the model the GA144 program must match

Test signal : the analysis filterbank of the encoder cuts a real song in
32 subbands, the two synthesis versions rebuild it.

usage : python synth.py song.mp3 [--seconds 10]     (needs numpy and ffmpeg)
"""
import argparse
import glob
import os
import shutil
import subprocess

import numpy as np

from table_d import D

DELAY = 481                       # analysis + synthesis, in samples
SB_ONE = 1 << 15                  # subband sample 1.0, headroom for the DCT

k = np.arange(32)
DCT = np.cos(np.outer(np.arange(32), 2 * k + 1) * np.pi / 64)          # X[m]
DCT_Q17 = np.clip(np.round(DCT * 131072), -131071, 131071).astype(np.int64)
ANALYSIS = np.cos(np.outer(2 * k + 1, np.arange(64) - 16) * np.pi / 64)
DWIN = np.array(D, dtype=np.int64)

# V[i], i = 0..63, from the 32 DCT outputs : (index, sign)
VMAP = ([(16 + i, 1) for i in range(16)] + [(0, 0)]
        + [(64 - n, -1) for n in range(33, 64)]
        + [(0, -1)] + [(n - 64, -1) for n in range(65, 80)])
V_IDX = np.array([i for i, _ in VMAP])
V_SGN = np.array([s for _, s in VMAP])
# U[0..511] taken from V[0..1023]
U_IDX = np.array([128 * i + j + (0 if j < 32 else 64)
                  for i in range(8) for j in range(64)])


def analysis(pcm):
    """pcm in [-1, 1) -> (steps, 32) subband samples."""
    c = DWIN / 65536 / 32
    x = np.zeros(512)
    out = np.empty((len(pcm) // 32, 32))
    for t in range(len(out)):
        x[32:] = x[:-32]
        x[:32] = pcm[32 * t:32 * t + 32][::-1]
        y = (c * x).reshape(8, 64).sum(axis=0)
        out[t] = ANALYSIS @ y
    return out


def synth_float(sb):
    v = np.zeros(1024)
    out = np.empty(sb.shape[0] * 32)
    win = DWIN / 65536
    for t, s in enumerate(sb):
        v[64:] = v[:-64]
        v[:64] = (DCT @ s)[V_IDX] * V_SGN
        out[32 * t:32 * t + 32] = (v[U_IDX] * win).reshape(16, 32).sum(axis=0)
    return out


def check18(a):
    """Largest magnitude ; fails if a value does not fit in 18 bits."""
    m = int(np.abs(a).max())
    assert m < 131072, "18 bit overflow : %d" % m
    return m


def synth_int(sb):
    """sb : (steps, 32) integers, SB_ONE = 1.0 -> 16 bit samples, peaks.

    The 36 bit products are summed (+* then +d on the chip) and only the sum
    is truncated : truncating every product loses 20 dB."""
    v = np.zeros(1024, dtype=np.int64)
    out = np.empty(sb.shape[0] * 32, dtype=np.int64)
    peak_x = peak_acc = 0
    for t, s in enumerate(sb):
        x = (DCT_Q17 @ s) >> 17                            # 32 x 32 products
        peak_x = max(peak_x, check18(x))
        v[64:] = v[:-64]
        v[:64] = x[V_IDX] * V_SGN
        # window : D is times 65536
        acc = (v[U_IDX] * DWIN).reshape(16, 32).sum(axis=0) >> 16
        peak_acc = max(peak_acc, check18(acc))
        out[32 * t:32 * t + 32] = np.clip(acc, -32768, 32767)
    return out, peak_x, peak_acc


def ffmpeg():
    found = shutil.which("ffmpeg")
    if found:
        return found
    base = os.environ.get("LOCALAPPDATA", "")
    return glob.glob(os.path.join(base, "Microsoft/WinGet/Packages/Gyan*/*/bin/ffmpeg.exe"))[0]


def load(path, start, seconds):
    """(2, n) floats at 48 kHz."""
    raw = subprocess.run(
        [ffmpeg(), "-v", "error", "-ss", str(start), "-t", str(seconds), "-i", path,
         "-f", "f32le", "-ac", "2", "-ar", "48000", "-"],
        capture_output=True, check=True).stdout
    return np.frombuffer(raw, dtype="<f4").reshape(-1, 2).T.astype(float)


def snr(ref, got):
    noise = got - ref
    return 10 * np.log10((ref ** 2).sum() / max((noise ** 2).sum(), 1e-30))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("file")
    ap.add_argument("--start", type=float, default=20)
    ap.add_argument("--seconds", type=float, default=10)
    a = ap.parse_args()
    for name, pcm in zip(("left", "right"), load(a.file, a.start, a.seconds)):
        pcm = np.clip(pcm, -1, 1)
        sb = analysis(pcm)
        ref = synth_float(sb)
        sbi = np.round(sb * SB_ONE).astype(np.int64)
        got, peak_x, peak_acc = synth_int(sbi)
        got = got / 32768
        orig = pcm[:len(ref) - DELAY]
        print("%-5s  peak subband %.2f   DCT %d   window %d  (limit 131071)"
              % (name, np.abs(sb).max(), peak_x, peak_acc))
        print("       float vs original %.1f dB   integer vs float %.1f dB"
              % (snr(orig, ref[DELAY:]), snr(ref, got)))


if __name__ == "__main__":
    main()
