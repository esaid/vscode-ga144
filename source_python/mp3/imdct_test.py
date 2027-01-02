#!/usr/bin/env python3
"""IMDCT of a long block (18 values -> 36 windowed samples) on the GA144,
compared bit for bit with the model of imdct.py.

  python source_python/mp3/imdct_test.py COM14 [--blocks 100]

Writes examples/mp3imdct.ga :
  607 keeps the 18 inputs, 604 indexes, 605 cosines, 606 MAC (18 results),
  506 unfolds them to 36, 507 window, 708 serial link."""
import argparse
import os
import subprocess
import sys
import time

import numpy as np

import imdct
import synth

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, ROOT)
import ga144_terminal  # noqa: E402

TIMED = 5000
QUARTER = [min(imdct.ONE, round(131072 * np.cos(n * np.pi / 72))) for n in range(37)]

PROGRAM = r"""\ IMDCT of a long block, written by source_python/mp3/imdct_test.py
\ path in : 708 -> 608 -> 607 , out : 507 -> 508 509 609 709 -> 708
node 608
wire north west
node 508
wire west east
node 509
wire west north
node 609
wire south north
node 709
wire south west

node 607
@Z18@
: load east b! 0 a! 17 for @b !+ unext ;
: replay west b! 17 for 0 a! 17 for @+ !b unext next ;
: go load replay go ;
: main go

node 604
\ n = (2p+19)(2m+1) mod 144 , p = 0..8 then 18..26 , m = 0..17
: wrap ( n - n ) -144 over . + -if drop ; then push drop pop ;
: row ( p - ) 2* 19 . + dup 2* over
  17 for dup !b over . + wrap next drop drop drop ;
: rows ( p - ) 8 for dup row 1 . + next drop ;
: go 0 rows 18 rows go ;
: main east b! go

node 605
\ cos( n pi / 72 ), n = 0..36
@QUARTER@
\ -if runs its block when T is negative
: fold ( n - n ) dup -73 . + -if drop ; then drop - 145 . + ;
: cosn ( n - c ) fold dup -37 . + -if drop a! @ ; then drop - 73 . + a! @ - 1 . + ;
: go west b! @b cosn east b! !b go ;
: main go

node 606
\ 0x10000 in the low word rounds the >> 17
: step ( h l - h l )
  @b west a! @ a! 16 push dup dup or begin +* unext - +* -
  push drop pop a 0x20000 or clc +d ;
: pack ( h l - x ) -if drop 2* 1 . + ; then drop 2* ;
: go 0 0x10000 17 for step next pack south a! ! go ;
: main east b! go
+cy
: cy.pad ;
: +d +d.cy ;
: +d.cy a! push a . + a! pop . + a ;
: clc clc.cy ;
: clc.cy dup dup or dup + drop ;
-cy

node 506
\ y[0..8] = p 0..8 , y[9..17] = p 18..26 ; the others by symmetry
@Z18@
: put ( a - a ) dup a! @ !b ;
: neg ( a - a ) dup a! @ - 1 . + !b ;
: go north b! 0 a! 17 for @b !+ unext east b!
  0 8 for put 1 . + next drop
  8 8 for neg -1 . + next drop
  9 8 for put 1 . + next drop
  17 8 for put -1 . + next drop go ;
: main go

node 507
\ window of a normal block, the product rounded : (x*w + 0x10000) >> 17
@WINDOW@
: one ( p - p )
  @b over a! @ a! 16 push dup dup or begin +* unext - +* -
  push drop pop a 0x20000 or
  15 for 2/ unext 3 and 1 . + 2/ over 2* . + push drop pop
  east a! ! ;
\ symmetric window : up then down
: go 0 17 for one 1 . + next drop 17 17 for one -1 . + next drop go ;
: main west b! go

node 708
include 708serial.ga
"""

CHECK = r""": recv18 ( - w ) dup 18ibits drop push drop pop ;
: frame 17 for recv18 south a! ! next 35 for east a! @ send drop next ;
: run frame run ;
: main io b! 2 !b run
"""

TIME = r""": feed 17 for 0 south a! ! next 35 for east a! @ drop next ;
: halt halt ;
: main io b! 500 for 262143 for unext next
  1 send drop @N@ for feed next 2 send drop halt
"""


def build(timed):
    text = PROGRAM + (TIME if timed else CHECK)
    for key, value in (("@Z18@", ", 0 " * 18), ("@N@", str(TIMED - 1)),
                       ("@QUARTER@", " ".join(", %d" % v for v in QUARTER)),
                       ("@WINDOW@", " ".join(", %d" % v for v in imdct.q17(imdct.WIN[0][:18])))):
        text = text.replace(key, value)
    ex = os.path.join(ROOT, "examples")
    with open(os.path.join(ex, "mp3imdct.ga"), "w", newline="\n") as f:
        f.write(text)
    subprocess.run([sys.executable, os.path.join(ROOT, "source_python", "gaparser2.py"),
                    "-dl", os.path.join(ROOT, "Libraries") + os.sep,
                    "-d", ex + os.sep, "-f", "mp3imdct.ga"],
                   cwd=os.path.join(ROOT, "source_python"), check=True,
                   capture_output=True)
    return os.path.join(ex, "mp3imdct_.ga")


def read_words(port, n, timeout):
    data, limit = b"", time.time() + timeout
    while len(data) < 4 * n and time.time() < limit:
        data += port.read(4 * n - len(data))
    out = []
    for i in range(0, len(data) - 3, 4):
        v = data[i + 1] | data[i + 2] << 8 | (data[i + 3] & 3) << 16
        out.append(v - 0x40000 if v & 0x20000 else v)
    return out


def spectra(count):
    """Real blocks from a loud passage of a song, then extreme and random ones."""
    path = os.path.join(ROOT, "documentation", "mp3_test.mp3")
    pcm = np.clip(synth.load(path, 20, 1)[0], -1, 1)
    real = np.round(imdct.forward(synth.analysis(pcm)) * synth.SB_ONE).astype(np.int64)
    real = real.reshape(-1, 18)
    real = real[np.abs(real).max(axis=1) > 100][:count - 20]
    rng = np.random.default_rng(1)
    extreme = [np.full(18, 7000), np.full(18, -7000)]
    rand = rng.integers(-20000, 20001, size=(18, 18))
    return np.concatenate([real, extreme, rand])


def timing(port_name):
    f = build(True)
    port = ga144_terminal.boot(port_name, f)
    port.timeout = 0.05
    stamps, limit = [], time.time() + 30
    while len(stamps) < 2 and time.time() < limit:
        if read_words(port, 1, 0.01):
            stamps.append(time.perf_counter())
    port.close()
    if len(stamps) < 2:
        sys.exit("timing : no answer")
    us = (stamps[1] - stamps[0]) / TIMED * 1e6
    print("one long block : %.0f us, %.0f %% of real time per channel at 48 kHz"
          % (us, us * 32 * 48000 / 576 / 1e4))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("port")
    ap.add_argument("--blocks", type=int, default=100)
    ap.add_argument("--time", action="store_true", help=argparse.SUPPRESS)
    a = ap.parse_args()
    if a.time:
        return timing(a.port)
    assert (imdct.q17(imdct.WIN[0]) == imdct.q17(imdct.WIN[0])[::-1]).all()
    assert (imdct.q17(imdct.COS36) == np.array(
        [[(QUARTER[min(n, 144 - n)] if min(n, 144 - n) <= 36 else -QUARTER[72 - min(n, 144 - n)])
          for n in (2 * p + 19) * (2 * imdct.m18 + 1) % 144] for p in range(36)])).all()
    blocks = spectra(a.blocks)
    want = [imdct.block36(x, 0, True).tolist() for x in blocks]
    ga_file = build(False)
    chips = ga144_terminal.compile_file(ga_file)
    for attempt in range(3):              # the serial boot fails now and then
        port = ga144_terminal.boot(a.port, ga_file, chips=chips)
        port.timeout = 0.2
        time.sleep(1)
        exact, got = 0, []
        for x, w in zip(blocks, want):
            port.write(b"".join(ga144_terminal.encode18(int(v)) for v in x))
            got = read_words(port, 36, 2)
            if got != w:
                break
            exact += 1
        port.close()
        if exact or len(got) == 36:
            break
    if exact != len(blocks):
        print("block %d : %d words" % (exact, len(got)))
        print("  got ", got)
        print("  want", want[exact])
        sys.exit(1)
    print("%d blocks, %d samples exact ( largest %d )"
          % (exact, 36 * exact, max(abs(v) for w in want for v in w)))
    # a program compiled with ga_tools needs a new process
    subprocess.run([sys.executable, os.path.abspath(__file__), a.port, "--time"], check=True)


if __name__ == "__main__":
    main()
