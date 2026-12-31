#!/usr/bin/env python3
"""Run examples/sramaddr.ga and name the faulty SRAM address lines.

  python source_python/sram_addr.py COM14

Line a(k) of the program is line A(k+2) of the address bus of node 009.  A run
with fewer than 42 words comes from the serial boot : run it again."""
import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import ga144_terminal  # noqa: E402

port = ga144_terminal.boot(sys.argv[1], os.path.join(ROOT, 'examples', 'sramaddr.ga'))
port.timeout = 0.2
buf, start = bytearray(), time.time()
while len(buf) < 168 and time.time() - start < 20:
    buf += port.read(168 - len(buf))
port.close()
if len(buf) != 168:
    sys.exit('incomplete answer (%d bytes), run again' % len(buf))
words = [buf[i + 1] | (buf[i + 2] << 8) | ((buf[i + 3] & 3) << 16)
         for i in range(0, 168, 4)]
wrong = 0
for title, part in (('written 20 -> 0', words[:21]), ('written 0 -> 20', words[21:])):
    print(title)
    for i, got in zip(range(20, -1, -1), part):
        if got != i:
            wrong += 1
            print('  marker %2d (%s) reads %d'
                  % (i, 'address 0' if i == 0 else 'a%d' % (i - 1), got))
print('address lines OK' if not wrong else '%d wrong markers' % wrong)
