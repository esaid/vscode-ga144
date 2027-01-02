#!/usr/bin/env python3
"""Window stage of the MP3 synthesis on the GA144 ( one channel ), compared
bit for bit with the model.

  python source_python/mp3/window_test.py COM14 [--steps 60]

Writes examples/mp3win.ga :
  608          the MAC
  607..600, 700..706   history of X[16..31], one node per age 0..14
  508..500, 400..406   history of X[0..16], one node per age 0..15
  609..617, 517..515     the 512 coefficients, played in a loop
  708          serial link : 32 values in, 32 samples out, at each step

out[j] uses one DCT output at the even ages ( X[16+j] or X[48-j] ) and
another one at the odd ages ( X[|16-j|] ), the signs are in the coefficients."""
import argparse
import os
import subprocess
import sys
import time

import numpy as np

import synth

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
import ga144_terminal  # noqa: E402

MAC = 608
UPPER = [607, 606, 605, 604, 603, 602, 601, 600, 700, 701, 702, 703, 704, 705, 706]
LOWER = [508, 507, 506, 505, 504, 503, 502, 501, 500, 400, 401, 402, 403, 404, 405, 406]
COEFS = [609, 610, 611, 612, 613, 614, 615, 616, 617, 517, 516, 515]
CHUNK = 46
WAIT = "500 for 262143 for unext next"       # every node loaded before any write
TIMED = 3000


def side(a, b):
    """Name of the port of node a which leads to its neighbour b."""
    if a // 100 == b // 100:
        assert abs(a - b) == 1
        return "east" if b > a else "west"
    assert abs(a - b) == 100
    return "north" if b > a else "south"


def coefficients():
    """The 512 words in the order the MAC takes them : for j, for age."""
    out = []
    for j in range(32):
        sign = 1 if j < 16 else (0 if j == 16 else -1)
        for i in range(8):
            out += [sign * synth.D[64 * i + j], -synth.D[64 * i + 32 + j]]
    return out


def history_node(line, k):
    """line "up" keeps X[16..31] (used at the even ages), "low" X[0..16] (odd ages)."""
    chain = UPPER if line == "up" else LOWER
    node, size = chain[k], 16 if line == "up" else 17
    parity = 0 if line == "up" else 1
    down = side(node, chain[k - 1] if k else MAC)
    up = side(node, chain[k + 1]) if k + 1 < len(chain) else None
    relay = sum(1 for age in range(k + 1, len(chain)) if age % 2 == parity)
    lines = ["node %d" % node, ", 0 " * size]
    if up:
        lines.append(": shift %s b! 0 a! %d for @+ !b unext %s b! 0 a! %d for @b !+ unext ;"
                     % (up, size - 1, down, size - 1))
    else:
        lines.append(": shift 0 a! %d for @b !+ unext ;" % (size - 1))
    if k % 2 != parity:        # only a delay : passes the values of the farther nodes
        body = "%s a! %d for @ !b unext " % (up, 32 * relay - 1) if relay else ""
        lines.append(": go shift " + body + "go ;")
    else:
        tail = " %s a! %d for @ !b unext" % (up, relay - 1) if relay else ""
        lines.append(": one ( p - p ) dup a! @ !b%s ;" % tail)
        if line == "up":       # X[16..31], any, X[31..17]
            lines.append(": go shift 0 15 for one 1 . + next drop 0 one drop "
                         "15 14 for one -1 . + next drop go ;")
        else:                  # X[16..0], X[1..15]
            lines.append(": go shift 16 16 for one -1 . + next drop "
                         "1 14 for one 1 . + next drop go ;")
    lines.append(": main %s %s b! go" % (WAIT, down))
    return lines


def coef_node(c, words):
    node = COEFS[c]
    near = side(node, COEFS[c - 1] if c else MAC)
    own = words[CHUNK * c:CHUNK * c + CHUNK]
    rest = len(words) - CHUNK * c - len(own)
    go = ": go 0 a! %d for @+ !b unext" % (len(own) - 1)
    if rest:
        go += " %s a! %d for @ !b unext" % (side(node, COEFS[c + 1]), rest - 1)
    return ["node %d" % node, " ".join(", %d" % v for v in own), go + " go ;",
            ": main %s %s b! go" % (WAIT, near)]


def program(timed):
    words = coefficients()
    lines = ["\\ Window of the MP3 synthesis, written by source_python/mp3/window_test.py",
             "require maths", ""]
    for line, chain in (("up", UPPER), ("low", LOWER)):
        for k in range(len(chain)):
            lines += history_node(line, k) + [""]
    for c in range(len(COEFS)):
        lines += coef_node(c, words) + [""]
    lines += ["node 708", "include 708serial.ga",
              ": recv18 ( - w ) dup 18ibits drop push drop pop ;"]
    if timed:
        lines += [": feed 31 for 0 south a! ! next 31 for south a! @ drop next ;",
                  ": halt halt ;",
                  ": main io b! %s 500 for 262143 for unext next" % WAIT,
                  "  1 send drop 9 for %d for feed next next 2 send drop halt" % (TIMED // 10 - 1)]
    else:
        lines += [": frame 31 for recv18 south a! ! next 31 for south a! @ send drop next ;",
                  ": run frame run ;",
                  ": main io b! 2 !b run"]
    # the MAC last : the pre-processor appends the library words to the last node
    lines += ["",
             "node %d" % MAC,
             ": mac ( h l x - h l ) %s a! @ a! 16 push dup dup or begin +* unext - +* -" % side(MAC, COEFS[0]),
             "  push drop pop a 0x20000 or clc +d ;",
             "\\ one value of the upper line, one of the lower line",
             ": pair ( h l - h l ) @b mac %s a! @ mac ;" % side(MAC, LOWER[0]),
             "\\ bits 16 to 33 of the 36 bit sum",
             ": pack ( h l - x ) 15 for 2/ unext 3 and over 2* 2* . + push drop pop ;",
             "\\ X[0..16] to the lower line, X[16..31] to the upper one",
             ": low %s b! ;" % side(MAC, LOWER[0]),
             ": upp %s b! ;" % side(MAC, UPPER[0]),
             ": input north a! low 15 for @ !b next @ dup !b upp !b 14 for @ !b next ;",
             ": outputs 31 for 0 0 7 for pair next pack north a! ! next ;",
             ": go input outputs go ;",
             ": main go"]
    return "\n".join(lines) + "\n"


def build(timed):
    ex = os.path.join(ROOT, "examples")
    with open(os.path.join(ex, "mp3win.ga"), "w", newline="\n") as f:
        f.write(program(timed))
    subprocess.run([sys.executable, os.path.join(ROOT, "source_python", "gaparser2.py"),
                    "-dl", os.path.join(ROOT, "Libraries") + os.sep,
                    "-d", ex + os.sep, "-f", "mp3win.ga"],
                   cwd=os.path.join(ROOT, "source_python"), check=True,
                   capture_output=True)
    return os.path.join(ex, "mp3win_.ga")


def read_words(port, n, timeout):
    data, limit = b"", time.time() + timeout
    while len(data) < 4 * n and time.time() < limit:
        data += port.read(4 * n - len(data))
    out = []
    for i in range(0, len(data) - 3, 4):
        w = data[i + 1] | data[i + 2] << 8 | (data[i + 3] & 3) << 16
        out.append(w - 0x40000 if w & 0x20000 else w)
    return out


def model(frames):
    """frames : the DCT outputs of each step -> the 32 samples of each step."""
    v = np.zeros(1024, dtype=np.int64)
    out = []
    for x in frames:
        v[64:] = v[:-64].copy()
        v[:64] = np.array(x)[synth.V_IDX] * synth.V_SGN
        out.append([int(s) for s in
                    (v[synth.U_IDX] * synth.DWIN).reshape(16, 32).sum(axis=0) >> 16])
    return out


def song_frames(steps):
    """DCT outputs of a loud passage of a real song."""
    path = os.path.join(ROOT, "documentation", "mp3_test.mp3")
    pcm = np.clip(synth.load(path, 20, 1)[0], -1, 1)
    sb = np.round(synth.analysis(pcm) * synth.SB_ONE).astype(np.int64)[100:100 + steps]
    return [[int(v) for v in (synth.DCT_Q17 @ s) >> 17] for s in sb]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("port")
    ap.add_argument("--steps", type=int, default=60)
    a = ap.parse_args()

    frames = song_frames(a.steps)
    want = model(frames)
    ga_file = build(False)
    chips = ga144_terminal.compile_file(ga_file)
    for attempt in range(3):              # the serial boot fails now and then
        port = ga144_terminal.boot(a.port, ga_file, chips=chips)
        port.timeout = 0.2
        time.sleep(1)
        exact, got = 0, []
        for x, w in zip(frames, want):
            port.write(b"".join(map(ga144_terminal.encode18, x)))
            got = read_words(port, 32, 2)
            if got != w:
                break
            exact += 1
        port.close()
        if exact or len(got) == 32:
            break
    peak = max(abs(s) for f in want for s in f)
    if exact == len(frames):
        print("%d steps, %d samples exact ( largest %d )" % (exact, 32 * exact, peak))
    else:
        print("step %d : %d words" % (exact, len(got)))
        print("  got ", got[:8])
        print("  want", want[exact][:8])
        sys.exit(1)

    if os.environ.get("NOTIME"):
        return
    # a program compiled with ga_tools needs a new process
    code = ("import sys,time; sys.path.insert(0, %r); sys.path.insert(0, %r)\n"
            "import window_test as w\n"
            "f = w.build(True); port = w.ga144_terminal.boot(%r, f); port.timeout = 0.05\n"
            "t = []\n"
            "limit = time.time() + 30\n"
            "while len(t) < 2 and time.time() < limit:\n"
            "    if w.read_words(port, 1, 0.01): t.append(time.perf_counter())\n"
            "us = (t[1] - t[0]) / w.TIMED * 1e6\n"
            "print('one step of 32 samples : %%.0f us, %%.0f %%%% of real time per channel at 48 kHz'"
            " %% (us, us * 1500 / 1e4))\n"
            % (os.path.dirname(os.path.abspath(__file__)), ROOT, a.port))
    subprocess.run([sys.executable, "-c", code], check=True)


if __name__ == "__main__":
    main()
