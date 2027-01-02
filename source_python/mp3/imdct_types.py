#!/usr/bin/env python3
"""IMDCT of the four block types (long, start, short, stop) on the GA144,
compared bit for bit with imdct.block36().

  python source_python/mp3/imdct_types.py COM14 [dump.npz]     (J26 in)

The block type goes before the 18 values : to 607 (then 606, 506, 507, 508,
509) and by 707 706 705 704 to the index node 604.
A short block is the same 18 x 18 product as a long one (rows : 3 windows of 6
outputs, zero cosines for the other windows) ; then 506 unfolds 3 times 12,
508 windows them and 509 adds them."""
import os
import subprocess
import sys
import time

import numpy as np

import imdct
import imdct_test
import synth
import window_test as w

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, ROOT)
import ga144_terminal  # noqa: E402

TIMED = 5000
ONE = imdct.ONE

PROGRAM = r"""\ IMDCT of the four block types, written by source_python/mp3/imdct_types.py
\ ---- 607 : block type and 18 inputs, replayed 18 times
node 607
@Z18@
: load @E607@ b! @b @W607@ b! !b @E607@ b! 0 a! 17 for @b !+ unext ;
: replay @W607@ b! 17 for 0 a! 17 for @+ !b unext next ;
: go load replay go ;
: main go

\ ---- 604 : row and column -> index in the cosine table
node 604
: wrap ( n - n ) -144 over . + -if drop ; then push drop pop ;
: row ( p - ) 2* 19 . + dup 2* over
  17 for dup !b over . + wrap next drop drop drop ;
: rows ( p - ) 8 for dup row 1 . + next drop ;
\ a short block : the indexes come from 603
: short @S604@ a! 0 ! 323 for @ !b next ;
: go @N604@ a! @ 2 or if drop 0 rows 18 rows go ; then drop short go ;
: main @E604@ b! go

\ ---- 603 : indexes of a short block, 36 is cos( pi / 2 ) = 0. RAM : window
node 603
, 0
: wrap ( n - n ) -144 over . + -if drop ; then push drop pop ;
: zeros ( n - ) -if drop ; then for 36 !b next ;
: srow ( p - ) 2* 7 . + dup 2* . + dup 2* over
  5 for 0 a! @ -1 . + zeros dup !b over . + wrap 0 a! @ - 2 . + zeros next
  drop drop drop ;
: three ( p - ) dup srow 1 . + dup srow 1 . + srow ;
: win ( w - ) 0 a! ! 0 three 6 three ;
: go @b drop 0 win 1 win 2 win go ;
: main @E603@ b! go

node 605
@QUARTER@
: fold ( n - n ) dup -73 . + -if drop ; then drop - 145 . + ;
: cosn ( n - c ) fold dup -37 . + -if drop a! @ ; then drop - 73 . + a! @ - 1 . + ;
: go @W605@ b! @b cosn @E605@ b! !b go ;
: main go

node 606
: step ( h l - h l )
  @b @W606@ a! @ a! 16 push dup dup or begin +* unext - +* -
  push drop pop a 0x20000 or clc +d ;
: pack ( h l - x ) -if drop 2* 1 . + ; then drop 2* ;
: one 0 0x10000 17 for step next pack @S606@ a! ! ;
: go @b @S606@ a! ! 17 for one next go ;
: main @E606@ b! go
+cy
: cy.pad ;
: +d +d.cy ;
: +d.cy a! push a . + a! pop . + a ;
: clc clc.cy ;
: clc.cy dup dup or dup + drop ;
-cy

\ ---- 506 : sends the 18 results to the unfolding node of their type
node 506
: go @N506@ b! @b dup @E506@ a! !
  2 or if drop 17 for @b @W506@ a! ! next 35 for @W506@ a! @ @E506@ a! ! next go ; then
  drop 2 for 5 for @b @S506@ a! ! next 11 for @S506@ a! @ @E506@ a! ! next next go ;
: main go

\ ---- 505 : 36 samples from the 18 results of a long block
node 505
@Z18@
: put ( a - a ) dup a! @ !b ;
: neg ( a - a ) dup a! @ - 1 . + !b ;
: go 0 a! 17 for @b !+ unext
  0 8 for put 1 . + next drop
  8 8 for neg -1 . + next drop
  9 8 for put 1 . + next drop
  17 8 for put -1 . + next drop go ;
: main @E505@ b! go

\ ---- 406 : 12 samples from the 6 of one window of a short block
node 406
@Z6@
: pu ( a - a ) 2 for dup a! @ !b 1 . + next ;
: pd ( a - a ) 2 for dup a! @ !b -1 . + next ;
: nd ( a - a ) 2 for dup a! @ - 1 . + !b -1 . + next ;
: go 0 a! 5 for @b !+ unext 0 pu -1 . + nd 4 . + pu -1 . + pd drop go ;
: main @N406@ b! go

\ ---- 507 : multiplies by the window of 407, a short block passes
node 507
: mul ( c - ) a! @b 16 push dup dup or begin +* unext - +* -
  push drop pop a 0x20000 or
  15 for 2/ unext 3 and 1 . + 2/ over 2* . + push drop pop @E507@ a! ! ;
: go @b dup @E507@ a! ! dup @S507@ a! !
  2 or if drop 35 for @S507@ a! @ mul next go ; then
  drop 35 for @b @E507@ a! ! next go ;
: main @W507@ b! go

\ ---- the long windows, one per node : 407 normal, 307 start, 207 stop
node 407
@WIN0@
: go @b if 2 or if 2 or @S407@ a! ! 35 for @S407@ a! @ !b next go ; then drop go ; then
  drop 0 a! 35 for @+ !b unext go ;
: main @N407@ b! go

node 307
@WIN1@
: go @b 1 or if drop 3 @S307@ a! ! 35 for @S307@ a! @ !b next go ; then
  drop 0 a! 35 for @+ !b unext go ;
: main @N307@ b! go

node 207
@WIN3@
: go @b drop 0 a! 35 for @+ !b unext go ;
: main @N207@ b! go

\ ---- 508 : the short window, 3 times
node 508
@SHORT@
: mul ( c - ) a! @b 16 push dup dup or begin +* unext - +* -
  push drop pop a 0x20000 or
  15 for 2/ unext 3 and 1 . + 2/ over 2* . + push drop pop @E508@ a! ! ;
: go @b dup @E508@ a! !
  2 or if drop 35 for @b @E508@ a! ! next go ; then
  drop 2 for 0 5 for dup a! @ mul 1 . + next drop 5 5 for dup a! @ mul -1 . + next drop next go ;
: main @W508@ b! go

\ ---- 509 : adds the three short windows as they come, RAM : 6 values
node 509
@Z6@
: pass ( n - ) for @b @N509@ a! ! next ;
: none 5 for 0 @N509@ a! ! next ;
: keep 0 a! 5 for @b !+ unext ;
: add 0 5 for dup a! @ @b . + @N509@ a! ! 1 . + next drop ;
: go @b 2 or if drop 35 pass go ; then
  drop none 5 pass keep add keep add 5 pass none go ;
: main @W509@ b! go

@WIRES@
node 708
include 708serial.ga
: recv18 ( - w ) dup 18ibits drop push drop pop ;
: kind ( bt - ) dup @I708@ a! ! @D708@ a! ! ;
@END@"""

CHECK = r""": frame recv18 kind 17 for recv18 @D708@ a! ! next 35 for @O708@ a! @ send drop next ;
: run frame run ;
: main io b! 2 !b run
"""

TIME = r""": feed @BT@ kind 17 for 0 @D708@ a! ! next 35 for @O708@ a! @ drop next ;
: halt halt ;
: main io b! 500 for 262143 for unext next
  1 send drop @N@ for feed next 2 send drop halt
"""


def program(bt=None):
    short = imdct.q17(imdct.WIN12)
    wires = ""
    for path in ([708, 608, 607], [708, 707, 706, 705, 704, 604], [509, 609, 709, 708]):
        wires += "".join("node %d\nwire %s %s\n\n" % (n, w.side(n, a), w.side(n, b))
                         for a, n, b in zip(path, path[1:], path[2:]))
    values = lambda seq: " ".join(", %d" % v for v in seq)
    text = PROGRAM.replace("@END@", CHECK if bt is None else TIME)
    ports = {"E607": (607, 608), "W607": (607, 606), "N604": (604, 704), "E604": (604, 605),
             "S604": (604, 603), "E603": (603, 604),
             "W605": (605, 604), "E605": (605, 606), "W606": (606, 605), "S606": (606, 506),
             "E606": (606, 607), "N506": (506, 606), "E506": (506, 507), "E507": (507, 508), "S506": (506, 406), "N406": (406, 506), "W506": (506, 505), "E505": (505, 506), "S507": (507, 407), "N407": (407, 507), "S407": (407, 307), "N307": (307, 407), "S307": (307, 207), "N207": (207, 307),
             "W507": (507, 506), "E508": (508, 509), "W508": (508, 507), "W509": (509, 508),
             "N509": (509, 609), "I708": (708, 707), "D708": (708, 608), "O708": (708, 709)}
    for key, (a, b) in ports.items():
        text = text.replace("@%s@" % key, w.side(a, b))
    for key, value in (("@Z18@", ", 0 " * 18), ("@Z6@", ", 0 " * 6),
                       ("@QUARTER@", values(imdct_test.QUARTER)), ("@WIN0@", values(imdct.q17(imdct.WIN[0]))),
                       ("@WIN1@", values(imdct.q17(imdct.WIN[1]))), ("@WIN3@", values(imdct.q17(imdct.WIN[3]))),
                       ("@SHORT@", values(short[:6])), ("@WIRES@", wires),
                       ("@BT@", str(bt)), ("@N@", str(TIMED - 1))):
        text = text.replace(key, value)
    return text


def build(bt=None):
    ex = os.path.join(ROOT, "examples")
    with open(os.path.join(ex, "mp3imdct4.ga"), "w", newline="\n") as f:
        f.write(program(bt))
    subprocess.run([sys.executable, os.path.join(ROOT, "source_python", "gaparser2.py"),
                    "-dl", os.path.join(ROOT, "Libraries") + os.sep,
                    "-d", ex + os.sep, "-f", "mp3imdct4.ga"],
                   cwd=os.path.join(ROOT, "source_python"), check=True,
                   capture_output=True)
    return os.path.join(ex, "mp3imdct4_.ga")


def blocks(dump):
    """(block type, 18 values) : from a real song, then full range random ones."""
    rng = np.random.default_rng(3)
    out = []
    if dump:
        recs = np.load(dump)["records"]
        for bt in range(4):
            x = np.round(recs[recs["bt"] == bt]["inp"].reshape(-1, 18).astype(float) * synth.SB_ONE)
            x = np.clip(x, -ONE, ONE).astype(np.int64)
            x = x[np.abs(x).max(axis=1) > 50]
            out += [(bt, v) for v in x[rng.choice(len(x), 60, replace=False)]]
    for bt in range(4):
        out += [(bt, v) for v in rng.integers(-20000, 20001, size=(10, 18))]
        out += [(bt, np.full(18, 7000)), (bt, np.full(18, -7000))]
    order = rng.permutation(len(out))                  # the types follow each other
    return [out[i] for i in order]


def timing(port_name, bt):
    port = ga144_terminal.boot(port_name, build(bt))
    port.timeout = 0.05
    stamps, limit = [], time.time() + 30
    while len(stamps) < 2 and time.time() < limit:
        if w.read_words(port, 1, 0.01):
            stamps.append(time.perf_counter())
    port.close()
    if len(stamps) < 2:
        sys.exit("timing : no answer")
    us = (stamps[1] - stamps[0]) / TIMED * 1e6
    print("block type %d : %.0f us, %.0f %% of real time for two channels"
          % (bt, us, us * 64 / 12288 * 100))


def signed(v):
    v &= 0x3FFFF
    return v - 0x40000 if v & 0x20000 else v


def main():
    if "--time" in sys.argv:
        return timing(sys.argv[1], int(sys.argv[-1]))
    args = sys.argv[1:]
    tests = blocks(args[1] if len(args) > 1 else None)
    want = [imdct.block36(x, bt, True).tolist() for bt, x in tests]
    ga_file = build()
    chips = ga144_terminal.compile_file(ga_file)
    for attempt in range(3):                  # the serial boot fails now and then
        port = ga144_terminal.boot(args[0], ga_file, chips=chips)
        port.timeout = 0.2
        time.sleep(1)
        exact, got = 0, []
        for (bt, x), y in zip(tests, want):
            port.write(b"".join(ga144_terminal.encode18(int(v) & 0x3FFFF) for v in [bt, *x]))
            got = [signed(v) for v in w.read_words(port, 36, 2)]
            if got != y:
                break
            exact += 1
        port.close()
        if exact or len(got) == 36:
            break
    if exact != len(tests):
        print("block %d (type %d) : %d words" % (exact, tests[exact][0], len(got)))
        print("  got ", got)
        print("  want", want[exact])
        sys.exit(1)
    print("%d blocks exact : %s by type" % (exact, np.bincount([t for t, _ in tests]).tolist()))
    for bt in (0, 2):                          # ga_tools : one program per process
        subprocess.run([sys.executable, os.path.abspath(__file__), args[0], "--time", str(bt)],
                       check=True)


if __name__ == "__main__":
    main()
