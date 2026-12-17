#!/usr/bin/env python3
"""Test the serial port and read a few words from the GA144.

  python ga144_test.py COM12                 (tries 921600 baud, then lower speeds)
  python ga144_test.py /dev/ttyUSB0 460800   (this speed only)

1. opens the port
2. resets the chip, boots a tiny program in node 708 and reads back the four
   words it sends. Only pyserial is needed: the boot stream is embedded below. It is
   the same at every speed and for every chip: the program takes the bit time
   measured by the ROM of the chip (see ga144_autoserial.py).

The last line gives the speed, for Send and Terminal.
The program running in RAM is lost. The SPI flash is not touched.
"""
import base64
import sys
import time
import zlib

SPEEDS = [921600, 460800, 230400, 115200]  # tried in this order
ATTEMPTS = 3   # boots without answer before a speed is given up
CHECKS = 10    # reads, all correct, to accept a speed
SHOWN = 48  # received bytes displayed for each answer
VALUES = [144, 12345, 0x15555, 0x2AAAA]

# Boot stream (ga_tools, bootstream 708) of:
#   node 708
#   the words SERIAL of ga144_autoserial.py
#   : hang hang ;
#   its MAIN, then  io b!  144 send drop  12345 send drop  0x15555 send drop
#       0x2AAAA send drop  exit hang ;
STREAM = 'eNrt1v9n1VEcx/FLP0TEnCJFP0REP6QUo6spllKKHV2lGH1TWkppzDZLZapbinMtpRhLWTMrS31syifFKE05ty/6xljKnT5q1kq3dk/nfm7pOs9/oB8O18fx+rw8vD/3vu915TOj0kYuLKh0INs+qY5Ajkd6cUFuzxXPNkkXE1EZJ2UdudTtqGVuRy+HUw1nFZw1ZZ3+2FkXJ/1x0hM7NXHS868jN7gdtdHt6M1wauFsLeuU5tmB59qF56rDc+3Dcx2AcwhOA5wmOC1wjsBphXMCzik4Z+AoOG1wzuPzuui+h6IdTgecK5inE/N0w7kOpxfOLTh9cO7ACeHchzMA5yGcx3CelHVKe5gt28OS8wLOKzhvMc8Q5hmG8wFODk4E5wucMTjf4OThTMBJGNeZZFxnsnF2TE4x7vd0KpwKONPdjpzhdtQsOLPhzIEzF848OPPhLICzCM4SOJVwknCqjLNjaoVxdkxXw1kNZy3mWY95auCk4GyCswVOLZxtcHbC2Q2nDs5+OAfh1Ls7phvcHRPNcA7DOYp5WjHPSTin4ZyFo+Ccg3MBziU47XAuw7kK5xqcbnfHxA13x+RNOLfh9GGeu5jnHpwHcAbgPIIzCOcpnCycl3Bew3kHZwjOe/yOfcTv2AicCM4o5vmKeb7DycMp/O00RdoY+5KZlXI4p573ahP60Ic+9KEPfehDH/rQhz7830L9o5iIcSOz8d3BUB7fKwqBaBH2Wjz/Cuwt+1dfNO8RE0mZiZQVfn62V2EP02ZqE8iMEFUjxSQfymORTiRkfVxLRqrT6De2aTsVanTsz6Grq3SQqZQ9qEYh8uFvgdI2gw=='


def say(text):
    print(text, flush=True)


def fail(text):
    say('FAILED: ' + text)
    sys.exit(1)


def open_port(serial, name, speed):
    try:
        return serial.Serial(name, speed, timeout=0.1)
    except serial.SerialException as e:
        msg = str(e).lower()
        from serial.tools import list_ports
        ports = sorted(p.device for p in list_ports.comports())
        if 'filenotfound' in msg or 'no such file' in msg:
            fail('%s does not exist. Ports found: %s' % (name, ', '.join(ports) or 'none'))
        if sys.platform == 'win32' and ('permission' in msg or 'denied' in msg):
            fail('%s is already used by another program.' % name)
        if 'permission' in msg:
            fail('access to %s denied. Add yourself to the dialout group.' % name)
        if 'busy' in msg:
            fail('%s is already used by another program.' % name)
        fail('cannot open %s: %s' % (name, e))


def ftdi_config(name):
    """Settings of the FTDI driver for this port (read only, no admin rights needed):
    a list of (label, value, ok, wanted), empty when they cannot be read."""
    out = []
    if sys.platform == 'win32':
        import winreg
        root = r'SYSTEM\CurrentControlSet\Enum\FTDIBUS'
        try:
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, root) as bus:
                for i in range(winreg.QueryInfoKey(bus)[0]):
                    path = r'%s\%s\0000\Device Parameters' % (root, winreg.EnumKey(bus, i))
                    try:
                        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, path) as key:
                            if winreg.QueryValueEx(key, 'PortName')[0].upper() != name.upper():
                                continue
                            latency = winreg.QueryValueEx(key, 'LatencyTimer')[0]
                            data = winreg.QueryValueEx(key, 'ConfigData')[0]
                    except OSError:
                        continue
                    # ConfigData: option bits in bytes 0 and 1, then the receive and
                    # transmit sizes as (size / 64) - 1
                    rx, tx = (data[2] + 1) * 64, (data[3] + 1) * 64
                    boxes = bool(data[0] & 0x08) and bool(data[1] & 0x02)
                    out = [('USB receive size', '%d bytes' % rx, rx == 128, '128'),
                           ('USB transmit size', '%d bytes' % tx, tx == 128, '128'),
                           ('Latency timer', '%d ms' % latency, latency == 1, '1 ms'),
                           ('Set RTS on close + disable modem control at startup',
                            'checked' if boxes else 'not both checked', boxes,
                            'both checked')]
                    break
        except OSError:
            pass
    elif sys.platform.startswith('linux'):
        import os
        dev = os.path.basename(os.path.realpath(name))
        try:
            with open('/sys/bus/usb-serial/devices/%s/latency_timer' % dev) as f:
                latency = int(f.read())
            out = [('Latency timer', '%d ms' % latency, latency == 1, '1 ms')]
        except (OSError, ValueError):
            pass
    return out


def show_config(name):
    """Print the driver settings, return the number of unexpected ones."""
    settings = ftdi_config(name)
    if not settings:
        say('   driver settings: not available')
    for label, value, ok, wanted in settings:
        say('   %s: %s%s' % (label, value, '  OK' if ok else '  WARNING, expected ' + wanted))
    return sum(1 for s in settings if not s[2])


def expected():
    out = bytearray()
    for v in VALUES:
        # send shifts with 2/ : bit 17 is extended into the last byte
        sign = 0xFC if v & 0x20000 else 0
        out += bytes([0, v & 0xFF, (v >> 8) & 0xFF, (v >> 16) | sign])
    out.append(1)  # exit
    return bytes(out)


def read_chip(serial, name, speed):
    """Boot the chip and return the bytes it sends."""
    want = expected()
    port = open_port(serial, name, speed)
    try:
        port.setRTS(0)
        port.setRTS(1)
        time.sleep(0.05)  # the previous program may have been sending
        port.reset_input_buffer()
        port.write(zlib.decompress(base64.b64decode(STREAM)))
        port.flush()
        data = b''
        deadline = time.time() + 1
        while want not in data and time.time() < deadline:
            new = port.read(len(want))
            data += new
            if data and not new:  # it has answered, and the line is quiet
                break
        return data
    except serial.SerialException as e:
        fail('error on %s during the test: %s' % (name, e))
    finally:
        port.close()


def show_bytes(label, data):
    more = ' ...' if len(data) > SHOWN else ''
    say('      %s %3d bytes: %s%s' % (label, len(data), data[:SHOWN].hex(' '), more))


def try_speed(serial, name, speed):
    """Return (this speed works, the chip has answered something)."""
    want = expected()
    say('   %d baud' % speed)
    first = b''
    for _ in range(ATTEMPTS):
        first = read_chip(serial, name, speed)
        if first:
            break
    if not first:
        say('      no answer')
        return False, False
    answers = [first] + [read_chip(serial, name, speed) for _ in range(CHECKS - 1)]
    good = sum(want in data for data in answers)
    # show a wrong answer if there is one
    show_bytes('received', next((data for data in answers if want not in data), answers[0]))
    show_bytes('expected', want)
    say('      %d reads out of %d correct' % (good, CHECKS))
    # one boot without answer happens on a good link, wrong bytes do not
    ok = good == CHECKS or (good == CHECKS - 1 and b'' in answers)
    if not ok:
        say('      not reliable at this speed')
    return ok, True


def main():
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8')
    args = sys.argv[1:]
    try:
        name = args.pop(0)
        speeds = [int(args.pop(0))] if args else SPEEDS
        if args or speeds[0] <= 0:
            raise ValueError
    except (IndexError, ValueError):
        say(__doc__)
        sys.exit(2)
    try:
        import serial  # pyserial
    except ImportError:
        fail('pyserial is missing. Install it with: %s -m pip install pyserial' % sys.executable)
    open_port(serial, name, speeds[0]).close()
    say('1. Port %s: open' % name)
    warnings = show_config(name)
    say('2. Read from the GA144')
    answered = False
    for speed in speeds:
        found, answer = try_speed(serial, name, speed)
        answered = answered or answer
        if found:
            note = ', but check the port settings (see the GA144 Test output)' if warnings else ''
            # the extension reads the speed in this last line
            say('OK: the GA144 communicates on %s at %d baud%s' % (name, speed, note))
            return
    other = ' Try the automatic speed.' if len(speeds) == 1 else ''
    if answered:
        fail('port %s receives data, but it is wrong. '
             'Check the wiring (RX wire) and try again.%s' % (name, other))
    fail('port %s works, but the GA144 does not answer. Check the power, '
         'jumper J26 (IN), USB port A and the RX wire.%s' % (name, other))


if __name__ == '__main__':
    main()
