#!/usr/bin/env python3
"""The whole MP3 synthesis ( DCT, window, I2S output ), mono, on the GA144.

  python source_python/mp3/synth_chip.py COM14 test [--steps 200]
  python source_python/mp3/synth_chip.py COM14 play file.mp3 [--seconds S] [--peak DB]

test : serial boot ( J26 in ), the PC sends 32 subband samples per step and
compares the 32 output words with the model.  Writes examples/mp3synth.ga.
play : the subbands of the song are written in the SPI flash at 1 MB, and the
player at address 0 ( J26 in to write, then out and reset ).  Writes
examples/mp3play.ga. The subbands are computed on the PC from the audio file,
the chip rebuilds the sound : what is heard went through the chip synthesis.

Both variants use the same nodes ; only the source ( 705 ) and the end of the
output ( 517 ) change."""
import argparse
import os
import subprocess
import sys
import time

import numpy as np

import synth
import window_test as w

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path[:0] = [ROOT, os.path.dirname(HERE)]
import ga144_flash  # noqa: E402
import ga144_terminal  # noqa: E402
import sramplay  # noqa: E402

AUDIO = 0x100000

# window stage : MAC, history of X[16..31] and X[0..16], coefficients
w.MAC = 309
w.UPPER = [308, 307, 306, 305, 304, 303, 302, 301, 300, 200, 201, 202, 203, 204, 205]
w.LOWER = [209, 210, 211, 212, 213, 214, 215, 216, 116, 115, 114, 113, 112, 111, 110, 109]
w.COEFS = [310, 311, 312, 313, 314, 315, 316, 416, 415, 414, 413, 412]

CARRY = """+cy
: cy.pad ;
: +d +d.cy ;
: +d.cy a! push a . + a! pop . + a ;
: clc clc.cy ;
: clc.cy dup dup or dup + drop ;
-cy"""

MULTIPLY = "a! 16 push dup dup or begin +* unext - +* -\n  push drop pop a 0x20000 or clc +d ;"

DCT = r"""\ DCT : 505 stores the 32 subbands, 506 sums and differences, 507 replay,
\ 405 indexes, 406 cosines, 407 MAC, 408 holds the 32 results
node 505
@Z32@
: load north b! 0 a! 31 for @b !+ unext ;
: pairs east b! 0 15 for dup a! @ !b dup 31 or a! @ !b 1 . + next drop ;
: go load pairs go ;
: main go

node 506
@Z16@
: fold 0 a! 15 for west b! @b @b over over - 1 . + . + !+ . + east b! !b next ;
: go fold 0 a! 15 for @+ !b unext go ;
: main go

node 507
@Z32@
: load 0 a! 31 for @b !+ unext ;
: rows 15 for 0 a! 15 for @+ !b unext 16 a! 15 for @+ !b unext next ;
: go west b! load south b! rows go ;
: main go

node 405
: row ( m - ) dup 2* over 15 for dup !b over . + 0x7F and next drop drop drop ;
: go 0 31 for dup row 1 . + next drop go ;
: main @WAIT@ east b! go

node 406
@QUARTER@
\ -if runs its block when T is negative
: fold ( n - n ) dup -65 . + -if drop ; then drop - 129 . + ;
: cosn ( n - c ) fold dup -33 . + -if drop a! @ ; then drop - 65 . + a! @ - 1 . + ;
: go west b! @b cosn east b! !b go ;
: main go

node 407
: step ( h l - h l )
  @b west a! @ @MULTIPLY@
: pack ( h l - x ) -if drop 2* 1 . + ; then drop 2* ;
: go 0 0 15 for step next pack east a! ! go ;
: main north b! go
@CARRY@

node 408
@Z32@
: go west b! 0 a! 31 for @b !+ unext east b! 0 a! 31 for @+ !b unext go ;
: main go

\ between the DCT, the window and the output
node 409
: go west a! 31 for @ !b unext east a! 31 for @b ! unext go ;
: main south b! go

\ 16 bit saturation, then 18 bit sample
node 410
: clip ( x - y )
  -if 32767 over . + -if drop drop -32767 ; then drop ; then
  -32768 over . + -if drop ; then drop drop 32767 ;
: go @ clip 2* 2* !b go ;
: main west a! north b! go

node 510
wire south east
node 511-516
wire west east
"""

TEST_ENDS = r"""\ input : 708 -> 707 706 705 605 -> 505, output : 517 -> 617..608 -> 708
node 707
wire east west
node 706
wire east west
node 705
wire east south
node 605
wire north south
node 517
wire west north
node 617
wire south west
node 609-616
wire east west
node 608
wire east north

node 708
include 708serial.ga
: recv18 ( - w ) dup 18ibits drop push drop pop ;
: frame 31 for recv18 west a! ! next 31 for south a! @ send drop next ;
: run frame run ;
: main io b! 2 !b run
"""

PLAY_ENDS = r"""\ clocks and DAC as in flashplay.ga
node 417
: edge left a!  0x10000 !b @ drop  0x10800 !b @ drop ;
: bck  edge south a! 0x20000 !  north a! !  edge south a! 0x30000 ! ;
: main io b!  0x10000 !b  @WAIT@
: run 63 for bck next  run ;

node 317
: half  @ !b  south a! !  north a!  @ !b  30 for @ !b @ !b next ;
: main io b!  north a!
: frame 0x20000 half  0x30000 half  frame ;

node 217
: main io b!  north a!
: loop @ !b loop ;

node 517
: tick @ drop ;
: zero tick 0x20000 !b ;
: bit tick -if 0x30000 !b 2* ; then 0x20000 !b 2* ;
: chan zero  17 for bit next drop  12 for zero next ;
: get west a! @  south a! ;
: main io b!  south a!
: run get dup chan chan run ;

node 605
wire north south

\ node 705 must be the last node, the library words are appended here
node 705
: sext ( v - x ) dup 0x8000 and if drop 0x30000 or ; then drop ;
: main
    io b!  south a!  5
    @WAIT@
: play ( d - d )
    0x10 0 spi.read
: more ( d - d )
    0  15 for rbit ibit - next
    dup 0x8000 or if drop sext ! more ; then    \ 0x8000 : end
    drop drop spi.stop play ;
"""


def program(play):
    words = w.coefficients()
    lines = ["\\ MP3 synthesis, mono, written by source_python/mp3/synth_chip.py"]
    if play:
        lines.append("require spi")
    lines.append("")
    lines.append(DCT)
    mac = w.side(w.MAC, w.COEFS[0])
    lines += ["node %d" % w.MAC,
              ": mac ( h l x - h l ) %s a! @ a! 16 push dup dup or begin +* unext - +* -" % mac,
              "  push drop pop a 0x20000 or clc +d ;",
              ": pair ( h l - h l ) @b mac %s a! @ mac ;" % w.side(w.MAC, w.LOWER[0]),
              ": pack ( h l - x ) 15 for 2/ unext 3 and over 2* 2* . + push drop pop ;",
              ": low %s b! ;" % w.side(w.MAC, w.LOWER[0]),
              ": upp %s b! ;" % w.side(w.MAC, w.UPPER[0]),
              ": input north a! low 15 for @ !b next @ dup !b upp !b 14 for @ !b next ;",
              ": outputs 31 for 0 0 7 for pair next pack north a! ! next ;",
              ": go input outputs go ;",
              ": main go", CARRY, ""]
    for line, chain in (("up", w.UPPER), ("low", w.LOWER)):
        for k in range(len(chain)):
            lines += w.history_node(line, k) + [""]
    for c in range(len(w.COEFS)):
        lines += w.coef_node(c, words) + [""]
    lines.append(PLAY_ENDS if play else TEST_ENDS)
    text = "\n".join(lines) + "\n"
    quarter = [min(131071, round(131072 * np.cos(n * np.pi / 64))) for n in range(33)]
    for key, value in (("@MULTIPLY@", MULTIPLY), ("@CARRY@", CARRY), ("@WAIT@", w.WAIT),
                       ("@Z32@", ", 0 " * 32), ("@Z16@", ", 0 " * 16),
                       ("@QUARTER@", " ".join(", %d" % v for v in quarter))):
        text = text.replace(key, value)
    return text


def build(play):
    ex = os.path.join(ROOT, "examples")
    name = "mp3play" if play else "mp3synth"
    with open(os.path.join(ex, name + ".ga"), "w", newline="\n") as f:
        f.write(program(play))
    subprocess.run([sys.executable, os.path.join(ROOT, "source_python", "gaparser2.py"),
                    "-dl", os.path.join(ROOT, "Libraries") + os.sep,
                    "-d", ex + os.sep, "-f", name + ".ga"],
                   cwd=os.path.join(ROOT, "source_python"), check=True,
                   capture_output=True)
    return os.path.join(ex, name + "_.ga")


def chip_model(subbands):
    """The words leaving node 410 : saturated samples times 4, on 18 bits."""
    x = (synth.DCT_Q17 @ subbands.T >> 17).T
    x = (x + 0x20000) % 0x40000 - 0x20000
    out = np.array(w.model(x.tolist()))
    return (np.clip(out, -32767, 32767) * 4) & 0x3FFFF


def subbands_of(pcm16):
    """pcm16 : samples in 16 bit units -> (steps, 32) integers, 16 bits."""
    sb = synth.analysis(pcm16 / 32768)
    return np.clip(np.round(sb * synth.SB_ONE), -32767, 32767).astype(np.int64)


def prepare(args):
    ns = argparse.Namespace(file=args.file, start=args.start, seconds=args.seconds,
                            mono=True, peak=args.peak)
    return subbands_of(sramplay.prepare(ns, max_samples=7 * (1 << 20))[:, 0])


def test(args):
    args.file = args.file or os.path.join(ROOT, "documentation", "mp3_test.mp3")
    args.seconds = 2
    sb = prepare(args)[200:200 + args.steps]
    want = chip_model(sb)
    ga_file = build(False)
    chips = ga144_terminal.compile_file(ga_file)
    for attempt in range(3):
        port = ga144_terminal.boot(args.port, ga_file, chips=chips)
        port.timeout = 0.2
        time.sleep(1)
        exact, got = 0, []
        for s, line in zip(sb, want):
            port.write(b"".join(ga144_terminal.encode18(int(v)) for v in s))
            got = [v & 0x3FFFF for v in w.read_words(port, 32, 2)]
            if got != line.tolist():
                break
            exact += 1
        port.close()
        if exact or len(got) == 32:
            break
    if exact == len(sb):
        print("%d steps, %d samples exact" % (exact, 32 * exact))
    else:
        print("step %d : %d words" % (exact, len(got)))
        print("  got ", got[:8])
        print("  want", want[exact][:8].tolist())
        sys.exit(1)


def play(args):
    sb = prepare(args)
    data = sb.ravel().astype(">i2").tobytes() + b"\x80\x00"
    ga_file = build(True)
    print("%.1f s of sound, %d bytes" % (sb.size / sramplay.RATE, len(data)), flush=True)
    bridge = ga144_flash.Bridge(ga144_flash.load_ga_tools([]), args.port)
    try:
        bridge.unprotect()
        print("erasing...", flush=True)
        bridge.erase(len(data), AUDIO)
        print("writing...", flush=True)
        bridge.program(data, AUDIO)
        if bridge.verify(data, AUDIO) is not None:
            sys.exit("verify FAILED")
        print("subbands written and verified", flush=True)
    finally:
        bridge.port.close()
    # another process : ga_tools compiles only one program
    subprocess.run([sys.executable, os.path.join(ROOT, "ga144_flash.py"), args.port,
                    "write", ga_file], check=True)
    print("done : remove J26 and reset the kit")


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("port")
    ap.add_argument("action", choices=("test", "play"))
    ap.add_argument("file", nargs="?")
    ap.add_argument("--steps", type=int, default=200)
    ap.add_argument("--start", type=float, default=0)
    ap.add_argument("--seconds", type=float)
    ap.add_argument("--peak", type=float, default=-18)
    args = ap.parse_args()
    (test if args.action == "test" else play)(args)


if __name__ == "__main__":
    main()
