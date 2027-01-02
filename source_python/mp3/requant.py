#!/usr/bin/env python3
"""Stage 3 of the MP3 decoder : requantization, MS stereo, reordering of the
short blocks, alias reduction.

  ref : floating point, the formulas of ISO 11172-3
  int : 18 bit integers, the model the GA144 program must match

usage : python requant.py dump.npz [--all]     (dump made by ref_dump.py)
--all : also IMDCT and synthesis in integers, compared with the PCM of PDMP3.

Requantization in integers : for a value n = |is|
  pow43 : n < 256 from a table of (mantissa, exponent), above that n/8 or n/64
          from the same table, interpolated, times 16 or 256
  gain  : 2^(e/4), e in quarter steps : 4 mantissas, the rest is a shift
  MS    : 1/sqrt(2) is 2 quarter steps less, then M+S and M-S exactly."""
import argparse

import numpy as np

import imdct
import synth

ONE = synth.SB_ONE                       # 1.0 of a spectral value, Q15
TOP = 131071
PRETAB = [0] * 11 + [1, 1, 1, 1, 2, 2, 3, 3, 3, 2, 0]
# scale factor bands, long and short, 44.1 / 48 / 32 kHz
LONG = [[0, 4, 8, 12, 16, 20, 24, 30, 36, 44, 52, 62, 74, 90, 110, 134, 162, 196, 238, 288, 342, 418, 576],
        [0, 4, 8, 12, 16, 20, 24, 30, 36, 42, 50, 60, 72, 88, 106, 128, 156, 190, 230, 276, 330, 384, 576],
        [0, 4, 8, 12, 16, 20, 24, 30, 36, 44, 54, 66, 82, 102, 126, 156, 194, 240, 296, 364, 448, 550, 576]]
SHORT = [[0, 4, 8, 12, 16, 22, 30, 40, 52, 66, 84, 106, 136, 192],
         [0, 4, 8, 12, 16, 22, 28, 38, 50, 64, 80, 100, 126, 192],
         [0, 4, 8, 12, 16, 22, 30, 42, 58, 78, 104, 138, 180, 192]]
CI = np.array([-0.6, -0.535, -0.33, -0.185, -0.095, -0.041, -0.0142, -0.0037])
CS, CA = 1 / np.sqrt(1 + CI ** 2), CI / np.sqrt(1 + CI ** 2)


def _tables():
    mant, exp = np.zeros(257, np.int64), np.zeros(257, np.int64)
    for n in range(1, 257):
        v = n ** (4 / 3)
        e = int(np.floor(np.log2(v))) - 16          # mantissa in [2^16, 2^17)
        m = int(round(v / 2.0 ** e))
        if m > TOP:
            m, e = m >> 1, e + 1
        mant[n], exp[n] = m, e
    frac = np.array([int(round(2 ** (k / 4) * 65536)) for k in range(4)])   # Q16
    return mant, exp, frac


MANT, EXP, FRAC = _tables()
CS_Q17, CA_Q17 = imdct.q17(CS), imdct.q17(CA)


def exponents(r):
    """(576,) exponent of the gain of each line, in quarter steps, before reordering."""
    sf = int(r["sfreq"])
    gain = int(r["gain"]) - 210
    step = 4 if r["scale"] else 2
    e = np.empty(576, np.int64)
    short_from = 576
    if r["bt"] == 2:
        short_from = 36 if r["mixed"] else 0
    for b in range(22):                                   # long bands
        i0, i1 = LONG[sf][b], min(LONG[sf][b + 1], short_from)
        if i0 < i1:
            s = int(r["sfl"][b]) + (PRETAB[b] if r["preflag"] else 0) if b < 21 else 0
            e[i0:i1] = gain - step * s
    if short_from < 576:
        for b in range(13):
            width = SHORT[sf][b + 1] - SHORT[sf][b]
            for win in range(3):
                i0 = 3 * SHORT[sf][b] + win * width
                if i0 >= short_from:
                    s = int(r["sfs"][b][win]) if b < 12 else 0
                    e[i0:i0 + width] = gain - 8 * int(r["sg%d" % win]) - step * s
    return e


def pow43_int(n):
    """(mantissa Q0 of 17 bits, binary exponent) of n^(4/3), 0 <= n <= 8206."""
    if n < 256:
        return int(MANT[n]), int(EXP[n])
    shift = 3 if n < 2048 else 6
    k, f = n >> shift, n & ((1 << shift) - 1)
    m0, e0, m1, e1 = int(MANT[k]), int(EXP[k]), int(MANT[k + 1]), int(EXP[k + 1])
    m1 <<= e1 - e0                                     # 0 or 1
    m = m0 + (((m1 - m0) * f) >> shift)
    e = e0 + (4 if shift == 3 else 8)                  # 8^(4/3) = 16
    while m > TOP:
        m, e = m >> 1, e + 1
    return m, e


def line_int(v, e):
    """One spectral line : sign(v) |v|^(4/3) 2^(e/4) in Q15, rounded, 18 bits."""
    if v == 0:
        return 0
    m, x = pow43_int(abs(v))
    p = m * int(FRAC[e & 3])                           # 36 bit product, Q16
    shift = 16 - (x + (e >> 2) + 15)
    y = 0 if shift > 36 else (p + (1 << (shift - 1))) >> shift if shift > 0 else p << -shift
    y = min(y, TOP)
    return -y if v < 0 else y


def requantize(r, ms, integer):
    """One channel of one granule -> 576 lines, not reordered."""
    e = exponents(r) - (2 if ms else 0)
    v = r["is"].astype(np.int64)
    if integer:
        return np.array([line_int(int(a), int(b)) for a, b in zip(v, e)], np.int64)
    return np.sign(v) * np.abs(v).astype(float) ** (4 / 3) * 2.0 ** (e / 4)


def reorder(x, r):
    """Short blocks : band by band, window by window -> lines interleaved."""
    if r["bt"] != 2:
        return x
    sf, out = int(r["sfreq"]), x.copy()
    for b in range(3 if r["mixed"] else 0, 13):
        start, width = 3 * SHORT[sf][b], SHORT[sf][b + 1] - SHORT[sf][b]
        for win in range(3):
            out[start + win:start + 3 * width:3] = x[start + win * width:start + (win + 1) * width]
    return out


def antialias(x, r, integer):
    if r["bt"] == 2 and not r["mixed"]:
        return x
    out = x.copy()
    for sb in range(1, 2 if r["bt"] == 2 else 32):
        lo, hi = 18 * sb - 1 - np.arange(8), 18 * sb + np.arange(8)
        a, b = x[lo], x[hi]
        if integer:
            out[lo] = np.clip((a * CS_Q17 - b * CA_Q17 + (1 << 16)) >> 17, -TOP, TOP)
            out[hi] = np.clip((b * CS_Q17 + a * CA_Q17 + (1 << 16)) >> 17, -TOP, TOP)
        else:
            out[lo] = a * CS - b * CA
            out[hi] = b * CS + a * CA
    return out


def granule(recs, integer):
    """The one or two records of a granule -> [(spectrum before alias reduction,
    after it)] for each channel."""
    joint = recs[0]["mode"] == 1
    if joint and recs[0]["modeext"] & 1:
        raise NotImplementedError("intensity stereo")
    ms = bool(joint and recs[0]["modeext"] & 2)
    x = [requantize(r, ms, integer) for r in recs]
    if ms:
        x = [x[0] + x[1], x[0] - x[1]]
        if integer:
            x = [np.clip(a, -TOP, TOP) for a in x]
    out = []
    for a, r in zip(x, recs):
        a = reorder(a, r)
        out.append((a, antialias(a, r, integer)))
    return out


def snr(ref, got):
    return 10 * np.log10((ref ** 2).sum() / max(((got - ref) ** 2).sum(), 1e-30))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("dump")
    ap.add_argument("--all", action="store_true")
    a = ap.parse_args()
    data = np.load(a.dump)
    recs = data["records"]
    nch = 1 if recs[0]["mode"] == 3 else 2
    n = len(recs) // nch
    ref = np.zeros((n, nch, 2, 576))
    got = np.zeros((n, nch, 2, 576), np.int64)
    for g in range(n):
        pair = recs[g * nch:(g + 1) * nch]
        ref[g] = granule(pair, False)
        got[g] = granule(pair, True)
    theirs = recs["inp"].reshape(n, nch, 576).astype(float)
    print("%d granules, %d channels, largest spectral value %.2f" % (n, nch, np.abs(ref).max()))
    for ch in range(nch):
        print("channel %d : float vs PDMP3 %.1f dB   18 bit integer vs float %.1f dB"
              % (ch, snr(theirs[:, ch], ref[:, ch, 1]), snr(ref[:, ch, 1] * ONE, got[:, ch, 1])))
    diff = np.abs(ref[:, :, 1] - theirs).max(axis=2) > 1e-4
    print("channel granules which differ from PDMP3 : %d %s"
          % (diff.sum(), np.argwhere(diff)[:5].tolist()))
    if not a.all:
        return
    pcm = data["pcm"].reshape(-1, nch).astype(float)
    for ch in range(nch):
        spectra = got[:, ch, 1].reshape(n, 32, 18)
        types = recs[ch::nch]["bt"][:, None].repeat(32, axis=1)
        sub, _ = imdct.run(spectra, types, True)
        out, _, _ = synth.synth_int(sub)
        m = min(len(out), len(pcm))
        print("channel %d : whole back half in integers vs PDMP3 PCM %.1f dB"
              % (ch, snr(pcm[:m, ch], out[:m].astype(float))))


if __name__ == "__main__":
    main()
