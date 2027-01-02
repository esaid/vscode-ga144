#!/usr/bin/env python3
"""Check and time a 36 bit multiply-accumulate (MAC) in one F18A node.

  python source_python/mp3/mac_test.py COM14

Writes examples/mp3mac.ga : node 608 computes a dot product of 6 pairs and
node 708 sends the partial sums ; each one is compared with the PC.  Then
262144 dot products (1572864 MAC) are timed, then the same loop without the
multiply and the add."""
import os
import random
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
import ga144_terminal  # noqa: E402

DOTS = 4 * 65536
PAIRS = 6

PROGRAM = r"""\ 36 bit multiply-accumulate, written by source_python/mp3/mac_test.py
require maths

node 708
include 708serial.ga
: relay @ send drop relay ;
: main io b! south a! relay ;

node 608
\ 6 pairs ( data, coefficient ), then the pointer cell ( address 12 )
@DATA@
@OUT@
: init ( - h l ) 12 b! 0 !b 0 0 ;
\ signed 18 x 18 product added to h l.  The data ( 17 bits at most ) is in S,
\ the coefficient in A, A is free for the pointer between two steps.
\ As in ROM *.17 the last +* runs with T complemented : bit 17 of the low
\ word comes out inverted, 0x20000 or ( xor ) corrects it.
: step ( h l - h l )
  @b a! @+ @+ a !b
  a! 16 push dup dup or begin +* unext - +* -
  push drop pop a 0x20000 or clc +d ;
@REST@
"""

# variant : (word "out", rest of node 608, number of words expected)
VARIANTS = {
    "check": (": out ( w - ) north b! !b 12 b! ;",
              ": check ( - ) init 5 for step over out dup out next drop drop ;\n"
              ": main check warm", 2 * PAIRS),
    "mac": (": out ( w - ) north b! !b ;",
            ": dot ( - h l ) init 5 for step next ;\n"
            ": bench ( - ) 3 for 65535 for dot drop drop next next ;\n"
            ": main 1 out bench 2 out warm", 2),
    "loop": (": out ( w - ) north b! !b ;",
             ": idle ( - ) @b a! @+ @+ a !b drop drop ;\n"
             ": empty ( - ) 3 for 65535 for init 5 for idle next drop drop next next ;\n"
             ": main 1 out empty 2 out warm", 2),
}


def pairs(seed):
    if seed == 0:      # extreme values
        return [(-65535, 131071), (-65535, -131071), (65535, 131071),
                (65535, 131071), (-1, -1), (1, -131071)]
    r = random.Random(seed)
    return [(r.randint(-65535, 65535), r.randint(-131071, 131071))
            for _ in range(PAIRS)]


def expected(data):
    total, out = 0, []
    for x, c in data:
        total += x * c
        out += [(total >> 18) & 0x3FFFF, total & 0x3FFFF]
    return out


def run(com, data, variant):
    out, rest, total = VARIANTS[variant]
    src = PROGRAM.replace("@DATA@", " ".join(", %d" % v for p in data for v in p) + " , 0")
    src = src.replace("@OUT@", out).replace("@REST@", rest)
    ex = os.path.join(ROOT, "examples")
    with open(os.path.join(ex, "mp3mac.ga"), "w", newline="\n") as f:
        f.write(src)
    subprocess.run([sys.executable, os.path.join(ROOT, "source_python", "gaparser2.py"),
                    "-dl", os.path.join(ROOT, "Libraries") + os.sep,
                    "-d", ex + os.sep, "-f", "mp3mac.ga"],
                   cwd=os.path.join(ROOT, "source_python"), check=True,
                   capture_output=True)
    port = ga144_terminal.boot(com, os.path.join(ex, "mp3mac_.ga"))
    port.timeout = 0.2
    last = time.time()
    words, stamps, buf = [], [], bytearray()
    while len(words) < total and time.time() - last < 20:
        byte = port.read(1)
        if not byte:
            continue
        buf += byte
        if len(buf) == 4:
            stamps.append(time.perf_counter())
            words.append(buf[1] | (buf[2] << 8) | ((buf[3] & 3) << 16))
            buf.clear()
            last = time.time()
    port.close()
    return words, stamps


def run_retry(com, data, variant):
    """The serial boot fails now and then : up to 3 attempts."""
    for _ in range(3):
        words, stamps = run(com, data, variant)
        if len(words) == VARIANTS[variant][2] and (variant == "check" or words == [1, 2]):
            break
    return words, stamps


def main():
    com = sys.argv[1]
    for seed in range(4):
        data = pairs(seed)
        words, _ = run_retry(com, data, "check")
        want = expected(data)
        bad = [i for i, (a, b) in enumerate(zip(words, want)) if a != b]
        if len(words) != len(want) or bad:
            print("set %d : %d words of %d, wrong at %s" % (seed, len(words), len(want), bad))
            print("  got ", words)
            print("  want", want)
        else:
            print("set %d : %d partial sums exact" % (seed, PAIRS))
    times = {}
    for variant in ("mac", "loop"):
        words, stamps = run_retry(com, pairs(1), variant)
        if words != [1, 2]:
            sys.exit("%s : unexpected answer %s" % (variant, words))
        times[variant] = (stamps[1] - stamps[0]) / (DOTS * PAIRS) * 1e9
    print("MAC %.1f ns  (loop alone %.1f ns, multiply and add %.1f ns)"
          % (times["mac"], times["loop"], times["mac"] - times["loop"]))


if __name__ == "__main__":
    main()
