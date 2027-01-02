#!/usr/bin/env python3
"""IMDCT, overlap and transposition in SRAM, synthesis and I2S output, mono,
long blocks, on the GA144. Kit with SRAM and PCM5102A (never with the PSRAM).

  python source_python/mp3/chain.py COM14 test [--granules 6]
  python source_python/mp3/chain.py COM14 play file.mp3 [--seconds S] [--peak DB]

test : serial boot (J26 in), the PC sends the spectra and compares the samples
with the model.  play : the spectra are written in the SPI flash at 1 MB and the
player at address 0 (J26 in to write, then out and reset). The spectra are
computed on the PC from the audio file (forward MDCT, no MP3 bitstream yet).

Left of the chip : flash, IMDCT, SRAM, DCT. Right : window and DAC."""
import argparse
import os
import subprocess
import sys
import time

import numpy as np

import imdct
import imdct_test
import overlap_test
import synth
import synth_chip
import window_test as w

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path[:0] = [ROOT, os.path.dirname(HERE)]
import ga144_flash  # noqa: E402
import ga144_terminal  # noqa: E402
import sramplay  # noqa: E402

AUDIO = 0x100000
WAIT = w.WAIT

# window stage
w.MAC = 310
w.UPPER = [311, 411, 412, 312, 313, 413, 414, 314, 315, 415, 416, 516, 515, 514, 513]
w.LOWER = [210, 211, 212, 213, 214, 215, 216, 116, 115, 114, 113, 112, 111, 110, 10, 11]
w.COEFS = [410, 510, 509, 609, 610, 611, 511, 512, 612, 613, 614, 615]

CARRY = synth_chip.CARRY
MAC = "a! 16 push dup dup or begin +* unext - +* -\n  push drop pop a 0x20000 or clc +d ;"
SEXT = ": sext ( w - x ) 0x8000 . + 0xFFFF and -32768 . + ;"

NODES = r"""
\ ---- IMDCT : 502 inputs, 505 indexes, 504 cosines, 503 MAC, 403 unfold, 402 window
node 502
@Z18@
: load north b! 0 a! 17 for @b !+ unext ;
: replay east b! 17 for 0 a! 17 for @+ !b unext next ;
: go load replay go ;
: main go

node 505
: wrap ( n - n ) -144 over . + -if drop ; then push drop pop ;
: row ( p - ) 2* 19 . + dup 2* over
  17 for dup !b over . + wrap next drop drop drop ;
: rows ( p - ) 8 for dup row 1 . + next drop ;
: go 0 rows 18 rows go ;
: main @WAIT@ west b! go

node 504
@QUARTER72@
: fold ( n - n ) dup -73 . + -if drop ; then drop - 145 . + ;
: cosn ( n - c ) fold dup -37 . + -if drop a! @ ; then drop - 73 . + a! @ - 1 . + ;
: go east b! @b cosn west b! !b go ;
: main go

node 503
: step ( h l - h l )
  @b east a! @ @MAC@
: pack ( h l - x ) -if drop 2* 1 . + ; then drop 2* ;
: go 0 0x10000 17 for step next pack south a! ! go ;
: main west b! go
@CARRY@

node 403
@Z18@
: put ( a - a ) dup a! @ !b ;
: neg ( a - a ) dup a! @ - 1 . + !b ;
: go north b! 0 a! 17 for @b !+ unext west b!
  0 8 for put 1 . + next drop
  8 8 for neg -1 . + next drop
  9 8 for put 1 . + next drop
  17 8 for put -1 . + next drop go ;
: main go

node 402
@WINDOW@
: one ( p - p )
  @b over a! @ a! 16 push dup dup or begin +* unext - +* -
  push drop pop a 0x20000 or
  15 for 2/ unext 3 and 1 . + 2/ over 2* . + push drop pop
  south a! ! ;
: go 0 17 for one 1 . + next drop 17 17 for one -1 . + next drop go ;
: main east b! go

\ windowed samples to the SRAM stage
node 302
wire north south
node 202
wire north south
node 102
wire north east
node 103
wire west east

\ waits until the chip is loaded, sends the zeros (overlap and buffers), then relays
node 104
: go @b ! go ;
: main @WAIT@ west b! east a! 2623 for 0 ! next go

\ ---- SRAM stage : 105 overlap-add, 106 master, 206 sign
node 105
@SEXT@
: sat ( x - y )
  -if 32767 over . + -if drop drop -32767 ; then drop ; then
  -32768 over . + -if drop ; then drop drop 32767 ;
: mix ( - v ) @b sext @ . + sat ;
: keeps 17 for @ sat !b next ;
: ptr ( r - r ) dup !b 18 . + ;
: pairs ( r - r ) 15 for 17 for mix !b next keeps ptr
  8 for mix !b mix - 1 . + !b next keeps ptr next ;
: go ( r - ) pairs -576 . + 0xC00 or go ;
\ zeros first : overlap and the two output buffers
: main east b! west a! 2623 for @ !b next 2048 go

node 106
: rd ( a - w ) 0 !b !b @b ;
: wr ( w a - ) 0x3FFFF !b - !b !b ;
: mix ( o q - o q ) over rd !  @ over wr 32 . + push 1 . + pop ;
: keep ( o - o ) @ over wr 1 . + ;
\ 18 samples of the previous granule, while the next one comes in
: emit @ north a! 17 for dup rd ! 1 . + next drop west a! ;
: sub ( p o - p o ) over 17 for mix next drop -18 . + 17 for keep next
  push 1 . + pop emit ;
\ in = buffer written by this granule, in xor 0xC00 = buffer played
: frame ( in - ) 0 31 for sub next drop -32 . + 0xC00 or frame ;
: main east b! west a! 0 2623 for keep next drop 1024 frame

node 206
@SEXT@
: go @ sext !b go ;
: main south a! west b! go

include sram.ga
include sram-minimal-master.ga

node 205
wire east north
node 305
wire south north

\ ---- DCT : 405 inputs, 406 sums, 407 replay, 208 indexes, 207 cosines,
\ 307 MAC, 308 results
node 405
@Z32@
: load south b! 0 a! 31 for @b !+ unext ;
: pairs east b! 0 15 for dup a! @ !b dup 31 or a! @ !b 1 . + next drop ;
: go load pairs go ;
: main go

node 406
@Z16@
: fold 0 a! 15 for west b! @b @b over over - 1 . + . + !+ . + east b! !b next ;
: go fold 0 a! 15 for @+ !b unext go ;
: main go

node 407
@Z32@
: load 0 a! 31 for @b !+ unext ;
: rows 15 for 0 a! 15 for @+ !b unext 16 a! 15 for @+ !b unext next ;
: go west b! load south b! rows go ;
: main go

node 208
: row ( m - ) dup 2* over 15 for dup !b over . + 0x7F and next drop drop drop ;
: go 0 31 for dup row 1 . + next drop go ;
: main @WAIT@ west b! go

node 207
@QUARTER64@
: fold ( n - n ) dup -65 . + -if drop ; then drop - 129 . + ;
: cosn ( n - c ) fold dup -33 . + -if drop a! @ ; then drop - 65 . + a! @ - 1 . + ;
: go east b! @b cosn north b! !b go ;
: main go

node 307
: step ( h l - h l )
  @b south a! @ @MAC@
: pack ( h l - x ) -if drop 2* 1 . + ; then drop 2* ;
: go 0 0 15 for step next pack east a! ! go ;
: main north b! go
@CARRY@

node 308
@Z32@
: go west b! 0 a! 31 for @b !+ unext east b! 0 a! 31 for @+ !b unext go ;
: main go

\ ---- between DCT, window and output
node 309
: go west a! 31 for @ !b unext north a! 31 for @b ! unext go ;
: main east b! go

node 409
: clip ( x - y )
  -if 32767 over . + -if drop drop -32767 ; then drop ; then
  -32768 over . + -if drop ; then drop drop 32767 ;
: go @ clip 2* 2* !b go ;
: main south a! west b! go

node 408
wire east north
node 508
wire south north
node 608
wire south north
"""

TEST_ENDS = r"""\ input : 708 -> 707 706 705 605 604 603 602 -> 502, output : 608 -> 708
node 707
wire east west
node 706
wire east west
node 705
wire east south
node 605
wire north west
node 604
wire east west
node 603
wire east west
node 602
wire east south

node 708
include 708serial.ga
: recv18 ( - w ) dup 18ibits drop push drop pop ;
\ one subband block in ; 32 samples out each time 32 have been emitted
: blk ( c - c ) 17 for recv18 west a! ! next 18 . +
  dup -32 . + -if drop ; then push drop pop
  31 for south a! @ send drop next ;
: run blk run ;
: main io b! 2 !b 0 run
"""

PLAY_ENDS = r"""\ output : 608 -> 708 ... 717 -> 617 -> 517
node 708
wire south east
node 709-716
wire west east
node 717
wire west south
node 617
wire north south

\ clocks and DAC as in flashplay.ga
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
: get north a! @  south a! ;
: main io b!  south a!
: run get dup chan chan run ;

node 605
wire north west
node 604
wire east west
node 603
wire east west
node 602
wire east south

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
    mac = w.side(w.MAC, w.COEFS[0])
    lines = ["\\ MP3 decoder back end, written by source_python/mp3/chain.py"]
    if play:
        lines.append("require spi")
    lines += ["", NODES, "node %d" % w.MAC,
              ": mac ( h l x - h l ) %s a! @ @MAC@" % mac,
              ": pair ( h l - h l ) @b mac %s a! @ mac ;" % w.side(w.MAC, w.LOWER[0]),
              ": pack ( h l - x ) 15 for 2/ unext 3 and over 2* 2* . + push drop pop ;",
              ": low %s b! ;" % w.side(w.MAC, w.LOWER[0]),
              ": upp %s b! ;" % w.side(w.MAC, w.UPPER[0]),
              ": input west a! low 15 for @ !b next @ dup !b upp !b 14 for @ !b next ;",
              ": outputs 31 for 0 0 7 for pair next pack west a! ! next ;",
              ": go input outputs go ;",
              ": main go", CARRY, ""]
    for line, chain in (("up", w.UPPER), ("low", w.LOWER)):
        for k in range(len(chain)):
            lines += w.history_node(line, k) + [""]
    for c in range(len(w.COEFS)):
        lines += w.coef_node(c, words) + [""]
    lines.append(PLAY_ENDS if play else TEST_ENDS)
    text = "\n".join(lines) + "\n"
    q64 = [min(imdct.ONE, round(131072 * np.cos(n * np.pi / 64))) for n in range(33)]
    for key, value in (("@MAC@", MAC), ("@CARRY@", CARRY), ("@SEXT@", SEXT),
                       ("@WAIT@", WAIT), ("@Z16@", ", 0 " * 16), ("@Z18@", ", 0 " * 18),
                       ("@Z32@", ", 0 " * 32),
                       ("@QUARTER64@", " ".join(", %d" % v for v in q64)),
                       ("@QUARTER72@", " ".join(", %d" % v for v in imdct_test.QUARTER)),
                       ("@WINDOW@", " ".join(", %d" % v for v in imdct.q17(imdct.WIN[0][:18])))):
        text = text.replace(key, value)
    return text


def build(play):
    ex = os.path.join(ROOT, "examples")
    name = "mp3dec_play" if play else "mp3dec_test"
    with open(os.path.join(ex, name + ".ga"), "w", newline="\n") as f:
        f.write(program(play))
    subprocess.run([sys.executable, os.path.join(ROOT, "source_python", "gaparser2.py"),
                    "-dl", os.path.join(ROOT, "Libraries") + os.sep,
                    "-d", ex + os.sep, "-f", name + ".ga"],
                   cwd=os.path.join(ROOT, "source_python"), check=True,
                   capture_output=True)
    return os.path.join(ex, name + "_.ga")


def model(spectra):
    """(granules, 32, 18) -> the words the chip sends to the DAC. The chip is one
    granule late : it plays a buffer while the next one is written."""
    sub = overlap_test.model(spectra)
    sub = np.concatenate([np.zeros((1, 576), np.int64), sub[:-1]])
    return synth_chip.chip_model(sub.reshape(-1, 32)).reshape(len(spectra), 576)


def test(args):
    path = os.path.join(ROOT, "documentation", "mp3_test.mp3")
    pcm = np.clip(synth.load(path, 20, 1)[0], -1, 1)
    spec = np.round(imdct.forward(synth.analysis(pcm)) * synth.SB_ONE).astype(np.int64)
    spec = spec[2:2 + args.granules]
    want = model(spec)
    ga_file = build(False)
    chips = ga144_terminal.compile_file(ga_file)
    for attempt in range(3):              # the serial boot fails now and then
        port = ga144_terminal.boot(args.port, ga_file, chips=chips)
        port.timeout = 0.2
        time.sleep(1)
        got, emitted, steps, failed = [], 0, 0, None
        for n, block in enumerate(spec.reshape(-1, 18)):
            port.write(b"".join(ga144_terminal.encode18(int(v)) for v in block))
            emitted += 18
            if emitted >= 32:
                emitted -= 32
                out = [v & 0x3FFFF for v in w.read_words(port, 32, 3)]
                got += out
                if out != want.ravel()[32 * steps:32 * steps + 32].tolist():
                    failed = steps
                    break
                steps += 1
        port.close()
        if failed is None or steps:
            break
    if failed is None:
        print("%d granules, %d samples exact ( %d not zero )"
              % (len(spec), 32 * steps, int((want.ravel()[:32 * steps] != 0).sum())))
    else:
        print("step %d (block %d) : %d words" % (failed, n, len(out)))
        print("  got ", out[:8])
        print("  want", want.ravel()[32 * failed:32 * failed + 8].tolist())
        sys.exit(1)


def play(args):
    ns = argparse.Namespace(file=args.file, start=args.start, seconds=args.seconds,
                            mono=True, peak=args.peak)
    pcm = sramplay.prepare(ns, max_samples=7 * (1 << 20))[:, 0]
    spec = imdct.forward(synth.analysis(pcm / 32768)) * synth.SB_ONE
    data = np.clip(np.round(spec), -32767, 32767).astype(">i2").tobytes() + b"\x80\x00"
    ga_file = build(True)
    print("%.1f s of sound, %d bytes" % (spec.size / sramplay.RATE, len(data)), flush=True)
    bridge = ga144_flash.Bridge(ga144_flash.load_ga_tools([]), args.port)
    try:
        bridge.unprotect()
        print("erasing...", flush=True)
        bridge.erase(len(data), AUDIO)
        print("writing...", flush=True)
        bridge.program(data, AUDIO)
        if bridge.verify(data, AUDIO) is not None:
            sys.exit("verify FAILED")
        print("spectra written and verified", flush=True)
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
    ap.add_argument("--granules", type=int, default=6)
    ap.add_argument("--start", type=float, default=0)
    ap.add_argument("--seconds", type=float)
    ap.add_argument("--peak", type=float, default=-18)
    args = ap.parse_args()
    (test if args.action == "test" else play)(args)


if __name__ == "__main__":
    main()
