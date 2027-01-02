#!/usr/bin/env python3
"""Run the DCT-32 of the MP3 synthesis on the GA144 and compare it, bit for
bit, with the model of synth.py.

  python source_python/mp3/dct_test.py COM14

Writes examples/mp3dct.ga (the 32 inputs are in node 605)."""
import os
import random
import subprocess
import sys
import time

import numpy as np

import synth

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
import ga144_terminal  # noqa: E402

TIMED = 10 * 32000 // 32                   # DCTs between the two markers
QUARTER = [
    min(131071, round(131072 * np.cos(n * np.pi / 64))) for n in range(33)]

PROGRAM = r"""\ DCT-32 of the MP3 synthesis, written by source_python/mp3/dct_test.py
\ x[m] = ( sum cos(m(2k+1)pi/64) s[k] ) >> 17 , even rows use s[k]+s[31-k],
\ odd rows s[k]-s[31-k] , 16 products per row.
require maths

node 708
include 708serial.ga
: all 31 for @ send drop next ;
: skip 9 for 31999 for @ drop next next ;
: stop stop ;
: main io b! south a! all 1 send drop skip 2 send drop stop

node 605
\ the 32 inputs, sent as pairs s[k] s[31-k]
@INPUTS@
: pairs 0 15 for dup a! @ !b dup 31 or a! @ !b 1 . + next drop ;
: go pairs go ;
: main 500 for 262143 for unext next east b! go

node 606
\ sends the 16 sums, keeps the 16 differences, then sends them
@ZERO16@
: fold 0 a! 15 for west b! @b @b over over - 1 . + . + !+ . + east b! !b next ;
: go fold 0 a! 15 for @+ !b unext go ;
: main 500 for 262143 for unext next go

node 607
\ the 32 folded values
@ZERO32@
: load 0 a! 31 for @b !+ unext ;
: rows 15 for 0 a! 15 for @+ !b unext 16 a! 15 for @+ !b unext next ;
: go west b! load east b! rows go ;
: main 500 for 262143 for unext next go

node 609
\ cos( n pi / 64 ), n = 0..32, 1.0 = 131071
@QUARTER@
\ -if runs its block when T is negative
: fold ( n - n ) dup -65 . + -if drop ; then drop - 129 . + ;
: cosn ( n - c ) fold dup -33 . + -if drop a! @ ; then drop - 65 . + a! @ - 1 . + ;
: go east b! @b cosn west b! !b go ;
: main go

node 610
\ the indexes m(2k+1) mod 128 of the 32 rows
: row ( m - ) dup 2* over 15 for dup !b over . + 0x7F and next drop drop drop ;
: go 0 31 for dup row 1 . + next drop go ;
: main 500 for 262143 for unext next west b! go

node 608
: step ( h l - h l )
  @b east a! @ a! 16 push dup dup or begin +* unext - +* -
  push drop pop a 0x20000 or clc +d ;
: pack ( h l - x ) -if drop 2* 1 . + ; then drop 2* ;
: go 0 0 15 for step next pack north a! ! go ;
: main west b! go
"""


def model(s):
    x = (synth.DCT_Q17 @ np.array(s, dtype=np.int64)) >> 17
    return [(int(v) + 0x20000) % 0x40000 - 0x20000 for v in x]      # 18 bits


def run(com, s):
    src = PROGRAM.replace("@INPUTS@", " ".join(", %d" % v for v in s))
    src = src.replace("@ZERO16@", ", 0 " * 16).replace("@ZERO32@", ", 0 " * 32)
    src = src.replace("@QUARTER@", " ".join(", %d" % v for v in QUARTER))
    ex = os.path.join(ROOT, "examples")
    with open(os.path.join(ex, "mp3dct.ga"), "w", newline="\n") as f:
        f.write(src)
    subprocess.run([sys.executable, os.path.join(ROOT, "source_python", "gaparser2.py"),
                    "-dl", os.path.join(ROOT, "Libraries") + os.sep,
                    "-d", ex + os.sep, "-f", "mp3dct.ga"],
                   cwd=os.path.join(ROOT, "source_python"), check=True,
                   capture_output=True)
    port = ga144_terminal.boot(com, os.path.join(ex, "mp3dct_.ga"))
    port.timeout = 0.2
    last = time.time()
    words, stamps, buf = [], [], bytearray()
    while len(words) < 34 and time.time() - last < 8:
        byte = port.read(1)
        if not byte:
            continue
        buf += byte
        if len(buf) == 4:
            stamps.append(time.perf_counter())
            w = buf[1] | (buf[2] << 8) | ((buf[3] & 3) << 16)
            words.append(w - 0x40000 if w & 0x20000 else w)
            buf.clear()
            last = time.time()
    port.close()
    return words, stamps


def vectors():
    r = random.Random(1)
    yield "one band", [32767] + [0] * 31
    yield "random 16 bit", [r.randint(-32767, 32767) for _ in range(32)]
    yield "random 17 bit", [r.randint(-65535, 65535) for _ in range(32)]
    yield "all +4000", [4000] * 32
    yield "all -4000", [-4000] * 32
    # subband samples of a real song
    for path in ("mp3_test.mp3", "mp3_7_06.mp3"):
        pcm = np.clip(synth.load(os.path.join(ROOT, "documentation", path), 20, 1)[0], -1, 1)
        sb = np.round(synth.analysis(pcm) * synth.SB_ONE).astype(int)
        loud = int(np.abs(sb).max(axis=1).argmax())
        yield path, [int(v) for v in sb[loud]]


def main():
    com = sys.argv[1]
    assert (synth.DCT_Q17[:, ::-1] ==
            synth.DCT_Q17 * np.where(np.arange(32) % 2, -1, 1)[:, None]).all()
    times = []
    for name, s in vectors():
        want = model(s)
        for _ in range(3):                  # the serial boot fails now and then
            words, stamps = run(com, s)
            if len(words) == 34:
                break
        if len(words) != 34 or words[32] != 1 or words[33] != 2:
            print("%-14s no complete answer : %d words %s" % (name, len(words), words[:4]))
            continue
        bad = [m for m in range(32) if words[m] != want[m]]
        times.append((stamps[33] - stamps[32]) / TIMED * 1e6)
        print("%-14s %s   largest output %d" % (
            name, "32 outputs exact" if not bad else "%d WRONG" % len(bad),
            max(map(abs, want))))
        for m in bad[:4]:
            print("     m = %2d got %d want %d" % (m, words[m], want[m]))
    if times:
        print("one DCT-32 : %.1f us, %.0f %% of the time in stereo at 48 kHz"
              % (sum(times) / len(times), 3000 * sum(times) / len(times) / 1e4))


if __name__ == "__main__":
    main()
