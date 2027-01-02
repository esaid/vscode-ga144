#!/usr/bin/env python3
"""Requantization of one MP3 line in the GA144 : sign(v) |v|^(4/3) 2^(e/4),
Q15 on 18 bits, bit for bit requant.line_int().

  python source_python/mp3/requant_chip.py COM14 [dump.npz]     (J26 in)

708 serial <-> 707 sign <-> 706 shift <-> 705 multiply <-> 704 cut
<-> 703 interpolation <-> 702 exponent <-> 701 700 600 500 400 300 table of mantissas (49 each).
The PC sends v, e, r : the line is computed r+2 times (for the timing)."""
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

TABLE = [701, 700, 600, 500, 400, 300]
PER = 49

NODES = r"""
\ ---- sign. RAM : 0 v
node 707
, 0
: abs ( v - n ) -if - 1 . + ; then ;
: sign ( y - y ) 0 a! @ -if drop - 1 . + ; then drop ;
: go @b dup 0 a! ! @b over
  if drop @W706@ a! ! abs ! @ sign !b go ; then drop drop drop 0 !b go ;
: main @E708@ b! go

\ ---- rounding shift. RAM : 0 u = product >> 16, 1 low word
node 706
, 0 , 0
: big ( - y ) 0x1FFFF ;
: lsr ( w - w ) 2/ big and ;
: sh ( w n - w ) if -1 . + push lsr pop sh ; then drop ;
: shift ( s - y )
  dup -16 . + -if drop drop big ; then drop
  dup -17 . + -if drop drop 0 a! @ -if drop big ; then
     1 a! @ 14 for 2/ unext 1 and . + -if drop big ; then ; then drop
  dup -35 . + -if drop -17 . + 0 a! @ over sh push drop pop
     dup 1 and push lsr pop . + ; then
  drop drop 0 ;
: ask ( - s ) @b @W705@ a! ! @b ! @ @ @ push 0 a! ! 1 a! ! pop ;
: go ask shift !b go ;
: main @E707@ b! go

\ ---- m * 2^(k/4) on 36 bits. RAM : 0..3 mantissas Q16, 4 e
node 705
@FRAC@ , 0
: go @b 4 a! ! @b @W704@ a! ! @ @            \ ( m x )
  - 4 a! @ 2/ 2/ - . + 3 . + push            \ s = 1 - x - e/4
  4 a! @ 3 and a! @ a!
  16 push dup dup or begin +* unext - +* -
  push drop pop a 0x20000 or                 \ ( high low )
  dup !b                                     \ low
  15 for 2/ unext 3 and                      \ bits 16 17
  push 2* 2* pop . +                         \ u
  !b pop !b go ;
: main @E706@ b! go

\ ---- n^(4/3) : cut n into k and f, normalize the result
node 704
: fit ( x m - ) -if 2/ 0x1FFFF and !b 1 . + !b ; then !b !b ;
: cut ( n c mask bias - )
  push push over pop and push dup push for 2/ unext
  @W703@ a! ! pop ! pop ! @ pop . + @ fit ;
: go @b dup -256 . + -if drop @W703@ a! ! 0 dup ! ! @ @ fit go ; then
    drop dup -2048 . + -if drop 2 7 4 cut go ; then drop 5 63 8 cut go ;
: main @E705@ b! go

\ ---- interpolation. RAM : 0 k, 1 m0, 2 x0, 3 c, 4 f
node 703
, 0 , 0 , 0 , 0 , 0
: look ( k - m x ) @W702@ a! ! @ @ ;
: dbl ( m d - m ) if drop 2* ; then drop ;
: get @b 0 a! ! @b 3 a! ! @b 4 a! !
  0 a! @ dup look 2 a! ! 1 a! !
  1 . + look 2 a! @ or dbl ;
: go get
  1 a! @ - . + 1 . +                         \ d = m1 - m0
  3 a! @ push 4 a! @ a! dup dup or begin +* unext
  push drop pop 1 a! @ . +
  2 a! @ !b !b go ;
: main @E704@ b! go

\ ---- exponent from the thresholds
node 702
@TH@
: go @b dup @W701@ a! ! @ !b
  0 a! @BASE@ @NTH@ for over @+ - . + 17 for 2/ unext . + next
  !b drop go ;
: main @E703@ b! go
"""


def thresholds():
    """(first exponent + ..., the values n - 1 where the exponent goes up)."""
    base = int(q.EXP[256])
    th = [next(n for n in range(1, 257) if q.EXP[n] >= x) - 1
          for x in range(int(q.EXP[1]) + 1, base + 1)]
    return base, th


def table_nodes():
    lines = []
    for k, node in enumerate(TABLE):
        up = TABLE[k - 1] if k else 702
        words = [int(q.MANT[n]) if n <= 256 else 0 for n in range(PER * k, PER * (k + 1))]
        lines.append("node %d" % node)
        lines += [" ".join(", %d" % v for v in words[i:i + 7]) for i in range(0, PER, 7)]
        if k + 1 < len(TABLE):
            lines.append(": go @b dup -%d . + -if drop a! @ !b go ; then\n"
                         "  push drop pop %s a! ! @ !b go ;" % (PER, w.side(node, TABLE[k + 1])))
        else:
            lines.append(": go @b a! @ !b go ;")
        lines += [": main %s b! go" % w.side(node, up), ""]
    return "\n".join(lines)


def program():
    base, th = thresholds()
    west = w.side(708, 707)
    text = NODES
    for key, value in (("@FRAC@", " ".join(", %d" % v for v in q.FRAC)),
                       ("@TH@", " ".join(", %d" % v for v in th)),
                       ("@BASE@", str(base)), ("@NTH@", str(len(th) - 1)),
                       ("@E708@", w.side(707, 708)), ("@W706@", w.side(707, 706)),
                       ("@E707@", w.side(706, 707)), ("@W705@", w.side(706, 705)),
                       ("@E706@", w.side(705, 706)), ("@W704@", w.side(705, 704)),
                       ("@E705@", w.side(704, 705)), ("@W703@", w.side(704, 703)),
                       ("@E704@", w.side(703, 704)), ("@W702@", w.side(703, 702)),
                       ("@E703@", w.side(702, 703)), ("@W701@", w.side(702, 701))):
        text = text.replace(key, value)
    return ("\\ MP3 requantization, written by source_python/mp3/requant_chip.py\n"
            + text + "\n" + table_nodes() + r"""
node 708
include 708serial.ga
: recv18 ( - w ) dup 18ibits drop push drop pop ;
: run recv18 recv18 recv18
  for over @W@ a! ! dup ! @ drop next
  over @W@ a! ! ! @ send drop run ;
: main io b! 2 !b run
""".replace("@W@", west))


def build():
    ex = os.path.join(ROOT, "examples")
    with open(os.path.join(ex, "mp3req.ga"), "w", newline="\n") as f:
        f.write(program())
    subprocess.run([sys.executable, os.path.join(ROOT, "source_python", "gaparser2.py"),
                    "-dl", os.path.join(ROOT, "Libraries") + os.sep,
                    "-d", ex + os.sep, "-f", "mp3req.ga"],
                   cwd=os.path.join(ROOT, "source_python"), check=True,
                   capture_output=True)
    return os.path.join(ex, "mp3req_.ga")


def vectors(dump):
    """Every |v| once, the limits of the shift, and lines of a real song."""
    rng = np.random.default_rng(1)
    v = [(0, 0)]
    for n in range(1, 8207):
        x = q.pow43_int(n)[1]
        s = int(rng.integers(17, 24))                       # mostly not saturated
        e = 4 * (1 - x - s) + int(rng.integers(0, 4))
        v.append((n if rng.integers(2) else -n, e))
    for n in (1, 2, 255, 256, 257, 2047, 2048, 8206):       # shift 12 .. 40
        x = q.pow43_int(n)[1]
        v += [(s2 * n, 4 * (1 - x - s) + k) for s in range(12, 41)
              for s2, k in ((1, s & 3), (-1, 3 - (s & 3)))]
    if dump:
        recs = np.load(dump)["records"]
        lines = []
        for r in recs:
            e = q.exponents(r) - 2
            i = np.nonzero(r["is"])[0]
            lines += zip(r["is"][i].astype(int).tolist(), e[i].tolist())
        v += [lines[i] for i in rng.choice(len(lines), 3000, replace=False)]
    return v


def main():
    dump = sys.argv[2] if len(sys.argv) > 2 else None
    tests = vectors(dump)
    ga_file = build()
    chips = ga144_terminal.compile_file(ga_file)
    for attempt in range(3):                      # the serial boot fails now and then
        port = ga144_terminal.boot(sys.argv[1], ga_file, chips=chips)
        port.timeout = 1
        time.sleep(0.5)

        def ask(v, e, r=0):
            port.write(b"".join(ga144_terminal.encode18(x & 0x3FFFF) for x in (v, e, r)))
            got = w.read_words(port, 1, 3)
            if not got:
                return None
            y = got[0] & 0x3FFFF
            return y - 0x40000 if y & 0x20000 else y

        if ask(1, 0) is not None:
            break
        port.close()
    bad = []
    for i, (v, e) in enumerate(tests):
        got, want = ask(v, e), q.line_int(v, e)
        if got != want:
            bad.append((v, e, got, want))
            if len(bad) >= 10 or got is None:
                break
        if i % 2000 == 1999:
            print("%d ..." % (i + 1), flush=True)
    if bad:
        sys.exit("FAILED ( v e chip model ) : %s" % bad)
    print("%d lines exact" % len(tests))
    # timing : the same line many times inside the chip
    n = 100000
    for name, v in (("table", 100), ("interpolated", 5000)):
        t = []
        for r in (0, n):
            t0 = time.time()
            assert ask(v, -40, r) == q.line_int(v, -40)
            t.append(time.time() - t0)
        us = (t[1] - t[0]) / n * 1e6
        print("%-13s %.1f us per line : %.0f %% of the time of a stereo granule"
              % (name, us, 100 * us * 1152 / 12288))
    port.close()


if __name__ == "__main__":
    main()
