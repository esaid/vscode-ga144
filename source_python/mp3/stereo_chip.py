#!/usr/bin/env python3
"""MS stereo, reordering of the short blocks and alias reduction in the GA144,
bit for bit requant.granule() after the requantization. Kit with SRAM.

  python source_python/mp3/stereo_chip.py COM14 dump.npz     (J26 in)

The two channels of a granule (requantized, 18 bits) go to the SRAM, two words
per line. Then each channel is read back, in the reordered order for a short
block (005), combined (206), and its subband edges are mixed (306 and 307, with 305 for
the low line and 406 for the high one, coefficients in 205 and 407). Mixed blocks are not handled."""
import os
import subprocess
import sys
import time

import numpy as np

import requant as q
import window_test as w

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, ROOT)
import ga144_terminal  # noqa: E402

CARRY = """+cy
: cy.pad ;
: +d +d.cy ;
: +d.cy a! push a . + a! pop . + a ;
: clc clc.cy ;
: clc.cy dup dup or dup + drop ;
-cy"""
# wires : input from 708 to 105, output from 307 to 708
INPUT = [708, 707, 706, 705, 704, 604, 504, 404, 304, 204, 104, 105]
OUTPUT = [307, 308, 408, 508, 608, 708]

NODES = r"""
\ ---- 105 : splits the lines for the SRAM, then the addresses to read
\ RAM : the two headers
node 105
@Z10@
: split ( w - ) dup 0xFFFF and ! 15 for 2/ unext 3 and ! ;
: long 0 575 for dup !b 2 . + next drop ;
: short @S105@ a! 0 ! 575 for @ !b next ;
: chan ( r - ) dup a! 4 for @+ !b unext 4 . + a! @ if drop long ; then drop short ;
: go @W105@ b! 0 a! 9 for @b !+ unext
  @E105@ a! 1151 for @b split next
  @E105@ b! 0 chan 5 chan go ;
: main go

\ ---- 005 : addresses of a short block. RAM : words of a band (2 * width)
node 5
@WIDTHS@
: trio ( w a - w a ) dup !b over . + dup !b over . + dup !b
  - over . + over . + - 2 . + ;
: band ( w a - a ) over 2/ -1 . + for trio next over . + over . + push drop pop ;
: short 0 0 12 for push dup a! @ pop band push 1 . + pop next drop drop ;
: go @b drop short go ;
: main @N005@ b! go

\ ---- 106 : SRAM master
node 106
: rd ( a - w ) 0 !b !b @b ;
: wr ( w a - ) 0x3FFFF !b - !b !b ;
: store @W106@ a! 0 2303 for @ over wr 1 . + next drop ;
: line @W106@ a! @ @N106@ a!
  dup rd ! 1 . + dup rd ! 1151 . + dup rd ! 1 . + rd ! ;
: chan 4 for @W106@ a! @ @N106@ a! ! next 575 for line next ;
: go store chan chan go ;
: main @E106@ b! go

include sram.ga
include sram-minimal-master.ga

\ ---- 206 : MS. RAM : m1 mask, sign, sign and 1, m0 mask
node 206
, 0 , 0 , 0 , 0
: val ( - w ) @ 0xFFFF and @ 3 and 15 for 2* unext . + ;
: sat ( a b - s )
  over over or -if drop . + ; then drop
  over . + over over or -if drop drop -if drop 0x20001 ; then drop 0x1FFFF ; then
  drop push drop pop ;
: fix ( s - s ) dup 0x20000 or if drop ; then drop drop 0x20001 ;
: one @S206@ a! val val
  0 a! @+ and @+ or @+ . + push @+ and pop sat fix !b ;
: head 0 3 for @S206@ a! @ over a! ! 1 . + next drop @S206@ a! @ !b ;
: go head 575 for one next go ;
: main @N206@ b! go

\ ---- 306 : puts the lines of the two sides of each edge together
\ RAM : 0..7 low side
node 306
@Z8@
: in ( - x ) @S306@ a! @ ;
: pass ( n - ) for in !b next ;
: hold 0 7 for in over a! ! 1 . + next drop ;
: fly 7 for
    pop dup push a! @ in                     \ loop counter : index in the buffer
    @W306@ a! over ! dup !  @N306@ a! ! !
    @W306@ a! @ !b  @N306@ a! @ !b
    next ;
: long 9 pass hold 30 for fly 1 pass hold next 0 a! 7 for @+ !b unext ;
: go in dup !b if drop long go ; then drop 575 pass go ;
: main @E306@ b! go

\ ---- 307 : the two sides of an edge come interleaved. RAM : 16 lines
node 307
@Z16@
: in ( - x ) @W307@ a! @ ;
: pass ( n - ) for in !b next ;
: edge 7 7 for
    in over a! !
    in over - 16 . + a! !
    -1 . + next drop 0 a! 15 for @+ !b unext ;
: long 9 pass 30 for edge 1 pass next 7 pass ;
: chan in if drop long ; then drop 575 pass ;
: go chan go ;
: main @E307@ b! go

node 305
@BUTTERFLY305@
: main @E305@ b! go

node 406
@BUTTERFLY406@
: main @S406@ b! go

\ their coefficients, sent in a loop
node 205
@LOW@
: go 0 a! 15 for @+ !b unext go ;
: main @N205@ b! go

node 407
@HIGH@
: go 0 a! 15 for @+ !b unext go ;
: main @W407@ b! go
"""

# one side of an edge : u * cs + v * s, RAM 0..15 pairs (cs, s), 16 pointer
BUTTERFLY = r""": mac ( h l x c - h l )
  a! 16 push dup dup or begin +* unext - +* -
  push drop pop a 0x20000 or clc +d ;
: coef ( - c ) @COEF@ a! @ ;
: pack ( h l - x )
  over 0x10000 . + -if drop drop -if drop 0x20001 ; then drop 0x1FFFF ; then drop
  -if drop 2* 1 . + ; then drop 2* ;
: fix ( s - s ) dup 0x20000 or if drop ; then drop drop 0x20001 ;
: go 0 0x10000 @b @b push coef mac pop coef mac pack fix !b go ;
@CARRY@"""


def wires(path):
    return "".join("node %d\nwire %s %s\n\n" % (n, w.side(n, a), w.side(n, b))
                   for a, n, b in zip(path, path[1:], path[2:]))


def program(sfreq):
    widths = [2 * (b - a) for a, b in zip(q.SHORT[sfreq], q.SHORT[sfreq][1:])]
    low = " ".join(", %d , %d" % (c, -s) for c, s in zip(q.CS_Q17, q.CA_Q17))
    high = " ".join(", %d , %d" % (c, s) for c, s in zip(q.CS_Q17, q.CA_Q17))
    text = NODES
    for node, source in ((305, 205), (406, 407)):
        text = text.replace("@BUTTERFLY%d@" % node,
                            BUTTERFLY.replace("@COEF@", w.side(node, source)))
    for key, value in (("@WIDTHS@", " ".join(", %d" % v for v in widths)),
                       ("@Z10@", ", 0 " * 10), ("@Z16@", ", 0 " * 16), ("@Z8@", ", 0 " * 8),
                       ("@W307@", w.side(307, 306)), ("@E307@", w.side(307, 308)),
                       ("@LOW@", low), ("@HIGH@", high), ("@CARRY@", CARRY),
                       ("@W105@", w.side(105, 104)), ("@E105@", w.side(105, 106)),
                       ("@W106@", w.side(106, 105)), ("@N106@", w.side(106, 206)),
                       ("@E106@", w.side(106, 107)),
                       ("@S206@", w.side(206, 106)), ("@N206@", w.side(206, 306)),
                       ("@S306@", w.side(306, 206)), ("@W306@", w.side(306, 305)),
                       ("@N306@", w.side(306, 406)), ("@E306@", w.side(306, 307)),
                       ("@E305@", w.side(305, 306)), ("@S406@", w.side(406, 306)),
                       ("@N205@", w.side(205, 305)), ("@S105@", w.side(105, 5)), ("@N005@", w.side(5, 105)), ("@W407@", w.side(407, 406))):
        text = text.replace(key, value)
    return ("\\ MP3 stereo and alias reduction, written by source_python/mp3/stereo_chip.py\n"
            + text + "\n" + wires(INPUT) + wires(OUTPUT) + """node 708
include 708serial.ga
: recv18 ( - w ) dup 18ibits drop push drop pop ;
: run 1161 for recv18 %s a! ! next
  1151 for %s a! @ send drop next run ;
: main io b! 2 !b run
""" % (w.side(708, 707), w.side(708, 608)))


def build(sfreq):
    ex = os.path.join(ROOT, "examples")
    with open(os.path.join(ex, "mp3ste.ga"), "w", newline="\n") as f:
        f.write(program(sfreq))
    subprocess.run([sys.executable, os.path.join(ROOT, "source_python", "gaparser2.py"),
                    "-dl", os.path.join(ROOT, "Libraries") + os.sep,
                    "-d", ex + os.sep, "-f", "mp3ste.ga"],
                   cwd=os.path.join(ROOT, "source_python"), check=True,
                   capture_output=True)
    return os.path.join(ex, "mp3ste_.ga")


def header(ms, ch, short):
    """m1 mask, sign, sign and 1, m0 mask, number of edges."""
    m0, m1 = (-1, -1) if ms else ((-1, 0) if ch == 0 else (0, -1))
    sign = -1 if ms and ch else 0
    return [m1, sign, sign & 1, m0, 0 if short else 31]


def model(x, ms, bt, sfreq):
    """x (2, 576) requantized -> (2, 576) lines ready for the IMDCT."""
    if ms:
        x = [np.clip(x[0] + x[1], -q.TOP, q.TOP), np.clip(x[0] - x[1], -q.TOP, q.TOP)]
    out = []
    for a, t in zip(x, bt):
        r = {"bt": t, "mixed": 0, "sfreq": sfreq}
        out.append(q.antialias(q.reorder(a, r), r, True))
    return np.array(out)


def cases(recs):
    """(name, x, ms, block types) : granules of the song and synthetic ones."""
    n = len(recs) // 2
    wanted = {}
    for g in range(100, n):
        pair = recs[2 * g:2 * g + 2]
        key = (int(pair[0]["bt"]), int(pair[0]["modeext"]) >> 1 & 1)
        if len(wanted.setdefault(key, [])) < 2 and np.count_nonzero(pair[0]["is"]) > 100:
            wanted[key].append(g)
    out = []
    for (bt, ms), gs in sorted(wanted.items()):
        for g in gs:
            pair = recs[2 * g:2 * g + 2]
            x = np.array([q.requantize(r, ms, True) for r in pair])
            out.append(("song %d" % g, x, ms, [int(r["bt"]) for r in pair]))
    rng = np.random.default_rng(2)
    for name, ms, bt in (("full scale MS", 1, [0, 0]), ("full scale short", 1, [2, 2]),
                         ("full scale LR", 0, [0, 2])):
        x = rng.integers(-q.TOP, q.TOP + 1, (2, 576))
        x[:, ::7] = q.TOP
        x[:, 3::11] = -q.TOP
        out.append((name, x, ms, bt))
    return out


def main():
    recs = np.load(sys.argv[2])["records"]
    sfreq = int(recs[0]["sfreq"])
    tests = cases(recs)
    ga_file = build(sfreq)
    chips = ga144_terminal.compile_file(ga_file)
    send = lambda port, words: port.write(
        b"".join(ga144_terminal.encode18(int(v) & 0x3FFFF) for v in words))
    failed = 0
    port = None
    for i, (name, x, ms, bt) in enumerate(tests):
        want = model(x, ms, bt, sfreq).ravel()
        words = header(ms, 0, bt[0] == 2) + header(ms, 1, bt[1] == 2) + x.ravel().tolist()
        for attempt in range(3):                  # the serial boot fails now and then
            if port is None:
                port = ga144_terminal.boot(sys.argv[1], ga_file, chips=chips)
                port.timeout = 1
                time.sleep(0.5)
            send(port, words)
            got = w.read_words(port, 1152, 4)
            if len(got) == 1152 or i:
                break
            port.close()
            port = None
        got = np.array([v & 0x3FFFF for v in got], np.int64)
        got[got >= 0x20000] -= 0x40000
        ok = len(got) == 1152 and (got == want).all()
        print("%-17s ms %d block types %d %d : %s" % (name, ms, bt[0], bt[1],
              "exact" if ok else "FAILED (%d words)" % len(got)), flush=True)
        if not ok:
            failed += 1
            if len(got) == 1152:
                bad = np.nonzero(got != want)[0]
                print("   %d differ, first %d : got %s want %s"
                      % (len(bad), bad[0], got[bad[:6]].tolist(), want[bad[:6]].tolist()))
            break
    port.close()
    if failed:
        sys.exit(1)


if __name__ == "__main__":
    main()
