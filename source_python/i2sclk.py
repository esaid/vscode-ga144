#!/usr/bin/env python3
"""Run examples/i2sclk.ga (BCK and LCK from the 6 MHz) and measure LCK.

  python source_python/i2sclk.py COM14 [i2ssine] [--keep SECONDS]

--keep leaves the port open after the measure, so that the chip goes on
running while the signals are measured on the pins."""
import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import ga144_terminal  # noqa: E402

FRAMES = 16384          # frames between two markers
MARKS = 11

NAME = sys.argv[2] if len(sys.argv) > 2 and not sys.argv[2].startswith('-') else 'i2sclk'
port = ga144_terminal.boot(sys.argv[1], os.path.join(ROOT, 'examples', NAME + '.ga'))
port.timeout = 0.2
stamps, buf, last = [], bytearray(), time.time()
while len(stamps) < MARKS and time.time() - last < 10:
    buf += port.read(1)
    if len(buf) == 4:
        if buf != b'\x00\x01\x00\x00':
            sys.exit('unexpected word %s, run again' % buf.hex())
        stamps.append(time.perf_counter())
        buf.clear()
        last = time.time()
if len(stamps) < MARKS:
    sys.exit('%d markers only : no clock on 417.17, or run again' % len(stamps))
period = (stamps[-1] - stamps[0]) / (MARKS - 1)
lck = FRAMES / period
print('LCK = %.3f kHz, BCK = %.4f MHz  (%d frames every %.4f s)'
      % (lck / 1e3, lck * 64 / 1e6, FRAMES, period))
if '--keep' in sys.argv:
    seconds = float(sys.argv[sys.argv.index('--keep') + 1])
    print('running for %g s : measure the pins now' % seconds, flush=True)
    time.sleep(seconds)
port.close()
