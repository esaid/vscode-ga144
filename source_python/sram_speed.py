#!/usr/bin/env python3
"""Run examples/sram_speed.ga and time the SRAM accesses (boards with SRAM only).

  python source_python/sram_speed.py COM12

examples/sram_speed_.ga must be pre-compiled (gaparser2).  The program writes
1048576 words, reads them back and runs the same loop without memory."""
import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import ga144_terminal  # noqa: E402

N = 16 * 65536            # words

port = ga144_terminal.boot(sys.argv[1], os.path.join(ROOT, 'examples', 'sram_speed_.ga'))
port.timeout = 0.2
last = time.time()
words, stamps, buf = [], [], bytearray()
while len(words) < 5 and time.time() - last < 30:
    data = port.read(1)
    if not data:
        continue
    buf += data
    if len(buf) == 4:
        stamps.append(time.perf_counter())
        words.append(buf[1] | (buf[2] << 8) | ((buf[3] & 3) << 16))
        buf.clear()
        last = time.time()
port.close()
if words[:4] != [1, 2, 3, 4] or len(words) < 5:
    sys.exit('unexpected answer: %s' % words)
write, read, empty = (stamps[k + 1] - stamps[k] for k in range(3))
for name, t in (('sram!', write), ('sram@', read), ('loop only', empty)):
    print('%-10s %7.3f s for %d words = %5.2f us per access, %6.0f kwords/s'
          % (name, t, N, t / N * 1e6, N / t / 1e3))
print('wrong words read: %d' % words[4])
