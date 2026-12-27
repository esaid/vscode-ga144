#!/usr/bin/env python3
"""Run examples/psram8m.ga (whole 8 MB of the kit2 PSRAM) and show the errors.

  python source_python/psram8m.py COM11 [psram8mb]

examples/psram8m_.ga (or the program named) must be pre-compiled (gaparser2)."""
import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import ga144_terminal  # noqa: E402

NAME = sys.argv[2] if len(sys.argv) > 2 else 'psram8m'
port = ga144_terminal.boot(sys.argv[1], os.path.join(ROOT, 'examples', NAME + '_.ga'))
port.timeout = 0.2
start = last = time.time()
words, buf = [], bytearray()
while len(words) < 129 and time.time() - last < 600:
    data = port.read(4)
    if not data:
        continue
    buf += data
    while len(buf) >= 4:
        if buf[0] != 0:
            sys.exit('bad byte %d after %d words' % (buf[0], len(words)))
        words.append(buf[1] | (buf[2] << 8) | ((buf[3] & 3) << 16))
        del buf[:4]
        last = time.time()
        n = len(words)
        if n == 129:
            print('control (wrong pattern, page 0) : %d errors, expected 65536'
                  % words[-1])
        else:
            m, page = (0, 0xFFFF)[(n - 1) // 64], 63 - (n - 1) % 64
            if words[-1] or page in (63, 32, 0):
                print('%7.1f s  m=%04X page %2d : %d errors'
                      % (last - start, m, page, words[-1]), flush=True)
port.close()
print('%d of 129 values received in %.0f s' % (len(words), time.time() - start))
for k, m in enumerate((0, 0xFFFF)):
    part = words[64 * k:64 * k + 64][:64]
    print('m=%04X : %d pages checked, %d wrong words out of %d'
          % (m, len(part), sum(part), 65536 * len(part)))
