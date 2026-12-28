#!/usr/bin/env python3
"""Run examples/srammemtest.ga (whole 1M x 16 SRAM, 57 patterns + control).

  python source_python/srammemtest.py COM12

examples/srammemtest_.ga must be pre-compiled (gaparser2)."""
import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import ga144_terminal  # noqa: E402

FIXED = [0x5A698421, 0x55555555, 0x33333333, 0x0F0F0F0F, 0x00FF00FF,
         0x0000FFFF, 0xAAAAAAAA, 0xCCCCCCCC, 0xF0F0F0F0, 0xFF00FF00,
         0xFFFF0000, 0xFFFFFFFF, 0x00000000]
# the program sends the table from its last entry to its first one
NAMES = ['fixed %08X' % v for v in reversed(FIXED)]
NAMES += ['random seed %04X' % ((0x2D31 + 1487 * k) & 0xFFFF) for k in range(44)]
NAMES += ['negative control']

port = ga144_terminal.boot(sys.argv[1], os.path.join(ROOT, 'examples', 'srammemtest_.ga'))
port.timeout = 0.2
start = last = time.time()


def word():
    global last
    buf = bytearray()
    while len(buf) < 4:
        data = port.read(4 - len(buf))
        if data:
            buf += data
            last = time.time()
        elif time.time() - last > 20:
            sys.exit('no answer any more after %d passes' % done)
    if buf[0] != 0:
        sys.exit('bad byte %d after %d passes (serial link)' % (buf[0], done))
    return buf[1] | (buf[2] << 8) | ((buf[3] & 3) << 16)


done, failed = 0, []
while done < len(NAMES):
    tag = word()
    if tag == 1:
        exp, got, addr, page = [word() for _ in range(4)]
        if NAMES[done] != 'negative control':
            print('  first error : page %d address %04X : read %04X, expected %04X'
                  % (page, addr, got, exp), flush=True)
    elif tag == 2:
        errors = word()
        name = NAMES[done]
        done += 1
        print('%6.1f s  %2d/%d %-20s %d errors'
              % (last - start, done, len(NAMES), name, errors), flush=True)
        if (errors == 0) == (name == 'negative control'):
            failed.append(name)
    else:
        sys.exit('unexpected value %d after %d passes' % (tag, done))
port.close()
print('%d passes in %.0f s : %s' % (done, time.time() - start,
      'all passed' if not failed else 'FAILED %s' % failed))
