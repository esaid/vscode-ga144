#!/usr/bin/env python3
"""IMDCT, overlap-add, frequency inversion and transposition in SRAM on the
GA144, compared bit for bit with the model. Long blocks, one channel.
Kit with SRAM only (never with the PSRAM).

  python source_python/mp3/overlap_test.py COM14 [--granules 20]

in  : 32 x 18 spectral values of a granule
out : 18 x 32 subband samples, in the order of the synthesis

Writes examples/mp3ovl.ga : the IMDCT nodes of imdct_test.py, then
  206 overlap-add, saturation, frequency inversion
  106 SRAM master (overlap at 0..575, samples at 1024..1599)
  105 sign of the 16 bit words read back."""
import argparse
import os
import subprocess
import sys
import time

import numpy as np

import imdct
import imdct_test
import synth

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, ROOT)
import ga144_terminal  # noqa: E402

TIMED = 100
WAIT = "500 for 262143 for unext next"

STAGE = r"""
\ windowed samples : 507 -> 407 307 207 -> 206
node 407
wire north south
node 307
wire north south
node 207
wire north west

node 206
: sext ( w - x ) 0xFFFF and dup 0x8000 and if drop 0x30000 or ; then drop ;
: sat ( x - y )
  -if 32767 over . + -if drop drop -32767 ; then drop ; then
  -32768 over . + -if drop ; then drop drop 32767 ;
: mix ( - v ) @b sext @ . + sat ;          \ overlap from 106, sample from 207
: keeps 17 for @ sat !b next ;
\ an even subband, then an odd one : every second sample changes its sign
: go 17 for mix !b next keeps 8 for mix !b mix - 1 . + !b next keeps go ;
: main @WAIT@ south b! east a! 575 for 0 !b next go

node 106
: rd ( a - w ) 0 !b !b @b ;
: wr ( w a - ) 0x3FFFF !b - !b !b ;
\ o = overlap address, q = 1024 + 32 t + subband
: mix ( o q - o q ) over rd !  @ over wr 32 . + push 1 . + pop ;
: keep ( o - o ) @ over wr 1 . + ;
: sub ( sb o - sb o ) over 1024 . + 17 for mix next drop -18 . + 17 for keep next
  push 1 . + pop ;
: out ( - ) west a! 1024 575 for dup rd ! 1 . + next drop north a! ;
: frame 0 0 31 for sub next drop drop out frame ;
\ 206 sends 576 zeros first : no overlap before the first granule
: main east b! north a! 0 575 for keep next drop frame

node 105
: sext ( w - x ) 0xFFFF and dup 0x8000 and if drop 0x30000 or ; then drop ;
: go @ sext !b go ;
: main east a! north b! go

include sram.ga
include sram-minimal-master.ga

\ samples back to the PC : 105 -> 205 305 405 505 504 503 603 703 704..707 -> 708
node 205
wire south north
node 305
wire south north
node 405
wire south north
node 505
wire south west
node 504
wire east west
node 503
wire east north
node 603
wire south north
node 703
wire south east
node 704-707
wire west east
"""

CHECK = r""": recv18 ( - w ) dup 18ibits drop push drop pop ;
: frame 575 for recv18 south a! ! next 575 for west a! @ send drop next ;
: run frame run ;
: main io b! 2 !b run
"""

TIME = r""": feed 575 for 0 south a! ! next 575 for west a! @ drop next ;
: halt halt ;
: main io b! 500 for 262143 for unext next 500 for 262143 for unext next
  1 send drop @N@ for feed next 2 send drop halt
"""


def program(timed):
    text = imdct_test.PROGRAM
    # the window writes to the south instead of the east, the old way back goes
    assert text.count("  east a! ! ;\n") == 1
    text = text.replace("  east a! ! ;\n", "  south a! ! ;\n")
    head = text[:text.index("node 508\n")]
    rest = text[text.index("node 607\n"):]
    assert rest.count(": main east b! go\n") == 2                 # 604 and 606
    rest = rest.replace(": main east b! go\n", ": main @WAIT@ east b! go\n", 1)
    text = head + rest.replace("node 708\ninclude 708serial.ga\n", "")
    text += STAGE + "\nnode 708\ninclude 708serial.ga\n" + (TIME if timed else CHECK)
    window = imdct.q17(imdct.WIN[0][:18])
    for key, value in (("@Z18@", ", 0 " * 18), ("@N@", str(TIMED - 1)), ("@WAIT@", WAIT),
                       ("@QUARTER@", " ".join(", %d" % v for v in imdct_test.QUARTER)),
                       ("@WINDOW@", " ".join(", %d" % v for v in window))):
        text = text.replace(key, value)
    return text


def build(timed):
    ex = os.path.join(ROOT, "examples")
    with open(os.path.join(ex, "mp3ovl.ga"), "w", newline="\n") as f:
        f.write(program(timed))
    subprocess.run([sys.executable, os.path.join(ROOT, "source_python", "gaparser2.py"),
                    "-dl", os.path.join(ROOT, "Libraries") + os.sep,
                    "-d", ex + os.sep, "-f", "mp3ovl.ga"],
                   cwd=os.path.join(ROOT, "source_python"), check=True,
                   capture_output=True)
    return os.path.join(ex, "mp3ovl_.ga")


def model(granules):
    """(granules, 32, 18) spectra -> (granules, 576) samples, as the chip."""
    store = np.zeros((32, 18), dtype=np.int64)
    out = []
    for spectrum in granules:
        s = np.empty((32, 18), dtype=np.int64)
        for sb in range(32):
            raw = imdct.block36(spectrum[sb], 0, True)
            s[sb] = np.clip(raw[:18] + store[sb], -32767, 32767)
            store[sb] = np.clip(raw[18:], -32767, 32767)
        s[1::2, 1::2] = -s[1::2, 1::2]
        out.append(s.T.ravel())
    return np.array(out)


def granules(count):
    """Consecutive granules of a loud passage, then two which saturate."""
    path = os.path.join(ROOT, "documentation", "mp3_test.mp3")
    pcm = np.clip(synth.load(path, 20, 2)[0], -1, 1)
    real = np.round(imdct.forward(synth.analysis(pcm)) * synth.SB_ONE).astype(np.int64)
    loud = np.stack([np.full((32, 18), 7000), np.full((32, 18), -7000)])
    return np.concatenate([real[2:2 + count - 2], loud])


def timing(port_name):
    port = ga144_terminal.boot(port_name, build(True))
    port.timeout = 0.05
    stamps, limit = [], time.time() + 40
    while len(stamps) < 2 and time.time() < limit:
        if imdct_test.read_words(port, 1, 0.01):
            stamps.append(time.perf_counter())
    port.close()
    if len(stamps) < 2:
        sys.exit("timing : no answer")
    ms = (stamps[1] - stamps[0]) / TIMED * 1e3
    print("one granule : %.2f ms, %.0f %% of real time per channel at 48 kHz"
          % (ms, ms / 12 * 100))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("port")
    ap.add_argument("--granules", type=int, default=20)
    ap.add_argument("--time", action="store_true", help=argparse.SUPPRESS)
    a = ap.parse_args()
    if a.time:
        return timing(a.port)
    spec = granules(a.granules)
    want = model(spec)
    ga_file = build(False)
    chips = ga144_terminal.compile_file(ga_file)
    for attempt in range(3):              # the serial boot fails now and then
        port = ga144_terminal.boot(a.port, ga_file, chips=chips)
        port.timeout = 0.2
        time.sleep(1)
        exact, got = 0, []
        for x, w in zip(spec, want):
            port.write(b"".join(ga144_terminal.encode18(int(v)) for v in x.ravel()))
            got = imdct_test.read_words(port, 576, 5)
            if got != w.tolist():
                break
            exact += 1
        port.close()
        if exact or len(got) == 576:
            break
    if exact != len(spec):
        bad = [i for i, (g, w) in enumerate(zip(got, want[exact])) if g != w]
        print("granule %d : %d words, %d wrong, first at %s"
              % (exact, len(got), len(bad), bad[:8]))
        print("  got ", [got[i] for i in bad[:8]])
        print("  want", [int(want[exact][i]) for i in bad[:8]])
        sys.exit(1)
    print("%d granules, %d samples exact ( %d saturated )"
          % (exact, 576 * exact, int((np.abs(want) == 32767).sum())))
    # a program compiled with ga_tools needs a new process
    subprocess.run([sys.executable, os.path.abspath(__file__), a.port, "--time"], check=True)


if __name__ == "__main__":
    main()
