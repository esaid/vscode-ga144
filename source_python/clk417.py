#!/usr/bin/env python3
"""Run examples/clk417.ga and measure the clock on pin 417.17.

  python source_python/clk417.py COM14"""
import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import ga144_terminal  # noqa: E402

PERIODS = 64 * 262144

port = ga144_terminal.boot(sys.argv[1], os.path.join(ROOT, 'examples', 'clk417.ga'))
port.timeout = 0.2


def word(wait):
    """next word and its arrival time, None if nothing comes"""
    buf, end = bytearray(), time.time() + wait
    while len(buf) < 4 and time.time() < end:
        buf += port.read(1)
    if len(buf) < 4:
        return None, 0
    return buf[1] | (buf[2] << 8) | ((buf[3] & 3) << 16), time.perf_counter()


highs, _ = word(10)
if highs is None:
    sys.exit('no answer, run again')
print('high samples : %d / 100000' % highs)
if highs < 1000:
    sys.exit('pin 417.17 stays low : no clock')
if highs > 99000:
    sys.exit('pin 417.17 stays high : no clock')
mark, t1 = word(5)
if mark != 1:
    sys.exit('start marker missing, run again')
mark, t2 = word(30)
if mark != 2:
    sys.exit('end marker missing : the pin stopped toggling')
print('%d periods in %.3f s : %.4f MHz' % (PERIODS, t2 - t1, PERIODS / (t2 - t1) / 1e6))
port.close()
