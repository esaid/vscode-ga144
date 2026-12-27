#!/usr/bin/env python3
"""Run examples/psram_full.ga then psram_fullr.ga, check on the PC.

  python source_python/psram_full.py COM11 [log.txt]

psram_full writes in QPI and reads in QPI ; psram_fullr reads the last pass in
SPI.  Both *_.ga must be pre-compiled (gaparser2)."""
import collections
import os
import subprocess
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import ga144_terminal  # noqa: E402

PINS = (0, 2, 5, 7)
WORDS = 4096
SHIFTS = (4, 3, 1, 0)          # data nibbles, first one first


def gather(v):
    return sum(1 << bit for bit, p in enumerate(PINS) if v & (1 << p))


def expected(i, m):
    return [gather((i >> s) ^ m) for s in SHIFTS]


def address(i):
    n = [gather(i >> s) for s in (6, 4, 3, 1, 0)] + [0]
    return int(''.join('%X' % x for x in n), 16) & 0x7FFFFF


def receive(port, total):
    words, buf, last = [], bytearray(), time.time()
    while len(words) < total and time.time() - last < 5:
        data = port.read(4096)
        if not data:
            continue
        last = time.time()
        buf += data
        while len(buf) >= 4:
            if buf[0] != 0:
                print('bad byte %d after %d words' % (buf[0], len(words)))
                return words
            words.append(buf[1] | (buf[2] << 8) | ((buf[3] & 3) << 16))
            del buf[:4]
    return words


def run(com, name, total):
    path = os.path.join(ROOT, 'examples', name)
    port = ga144_terminal.boot(com, path)
    port.timeout = 0.2
    words = receive(port, total)
    port.close()
    print('%s : %d words received, %d expected' % (name, len(words), total))
    return words


def check(words, m, kind, lines):
    size = 4 if kind == 'QPI EB' else 1
    bad = []                                   # (i, nibble, expected, got)
    seen = 0
    for pos, i in enumerate(range(WORDS - 1, -1, -1)):
        chunk = words[pos * size:(pos + 1) * size]
        if len(chunk) < size:
            break
        seen += 1
        if kind == 'QPI EB':
            got = [gather(v) for v in reversed(chunk)]
        else:
            got = [(chunk[0] >> s) & 15 for s in (12, 8, 4, 0)]
        bad += [(i, k, e, g) for k, (e, g) in
                enumerate(zip(expected(i, m), got)) if e != g]
    print('m=%05X %s : %d words checked, %d wrong words, %d wrong nibbles'
          % (m, kind, seen, len({b[0] for b in bad}), len(bad)))
    if bad:
        print('   by nibble position :',
              dict(sorted(collections.Counter(b[1] for b in bad).items())))
        print('   expected -> got :', ', '.join(
            '%X->%X x%d' % (e, g, n) for (e, g), n in
            collections.Counter((b[2], b[3]) for b in bad).most_common(6)))
    lines += ['m=%05X %s i=%4d addr=%06X nibble %d expected %X got %X'
              % (m, kind, i, address(i), k, e, g) for i, k, e, g in bad]


def main():
    assert len({address(i) for i in range(WORDS)}) == WORDS
    com = sys.argv[1]
    log = os.path.abspath(sys.argv[2]) if len(sys.argv) > 2 else None
    if len(sys.argv) > 3:                      # child : one program per process
        words = run(com, sys.argv[3], int(sys.argv[4]))
        with open(log, 'w') as f:
            f.write(' '.join(map(str, words)))
        return

    # ga_tools can compile only once per process
    got = []
    for name, total in (('psram_full_.ga', 8 * WORDS), ('psram_fullr_.ga', WORDS)):
        with tempfile.TemporaryDirectory() as tmp:
            out = os.path.join(tmp, 'words.txt')
            subprocess.run([sys.executable, __file__, com, out, name, str(total)],
                           check=True)
            with open(out) as f:
                got.append([int(w) for w in f.read().split()])
    lines = []
    check(got[0][:4 * WORDS], 0, 'QPI EB', lines)
    check(got[0][4 * WORDS:], 0x3FFFF, 'QPI EB', lines)
    check(got[1], 0x3FFFF, 'SPI 03', lines)
    print('\n'.join(lines[:20]))
    if log:
        with open(log, 'w') as f:
            f.write('\n'.join(lines) + '\n')


main()
