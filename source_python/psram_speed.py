#!/usr/bin/env python3
"""Run examples/psram_speed.ga and time the PSRAM accesses.

  python source_python/psram_speed.py COM11 [psram_speedb]

examples/psram_speed_.ga (or the program named) must be pre-compiled (gaparser2).  CE# is low during a
part of one access only, so the mean access time is an upper bound of it."""
import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import ga144_terminal  # noqa: E402

N = 16 * 65536            # words
NAME = sys.argv[2] if len(sys.argv) > 2 else 'psram_speed'
BURST = 8 if NAME.endswith('b') else 1

port = ga144_terminal.boot(sys.argv[1], os.path.join(ROOT, 'examples', NAME + '_.ga'))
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
MEM = 'sram' if NAME.startswith('sram') else 'psram'
for name, t in ((MEM + ('8!' if BURST > 1 else '!'), write),
                (MEM + ('8@' if BURST > 1 else '@'), read), ('loop only', empty)):
    print('%-10s %7.3f s for %d words = %5.2f us per access, %6.0f kwords/s'
          % (name, t, N, t / N * BURST * 1e6, N / t / 1e3))
if BURST == 1:          # the burst program does not check the data
    print('wrong words read: %d' % words[4])
