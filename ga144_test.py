#!/usr/bin/env python3
"""Test the serial port and read a few words from the GA144.

  python ga144_test.py COM12                 (tries 921600 baud, then lower speeds)
  python ga144_test.py /dev/ttyUSB0 460800   (this speed only)

1. opens the port
2. resets the chip, boots a tiny program in node 708 and reads back the four
   words it sends. Only pyserial is needed: the boot stream is embedded below.
3. the chip has no crystal: the program times each bit with a loop, made for a chip
   at its nominal speed. Loops from -10 % to +14 % are tried and the middle of the
   range that works is kept: this is the chip timing.

The last line gives the speed and the chip timing, for ga144_terminal.py --speed --timing.
The program running in RAM is lost. The SPI flash is not touched.
"""
import base64
import sys
import time
import zlib

SPEEDS = [921600, 460800, 230400, 115200]  # tried in this order
TIMINGS = range(-10, 15, 2)  # corrections of the bit loop, in %
MARGIN = 3     # number of consecutive corrections that must work
ATTEMPTS = 3   # boots without answer before a speed is given up
CHECKS = 10    # reads, all correct, to accept a speed
SHOWN = 48  # received bytes displayed for each answer
VALUES = [144, 12345, 0x15555, 0x2AAAA]

# Boot stream (ga_tools, bootstream 708, made for 460800 baud) of:
#   node 708
#   include 708serial.ga
#   : hang hang ;
#   : main io b!  144 send drop  12345 send drop  0x15555 send drop  0x2AAAA send drop
#       exit hang ;
STREAM = 'eNrt2P9nVXEcx/Hoh4iYI1L0Q0T0Q5ZidDXFUkqxj12lGH1TWkopxp2lmOqWjc+1lGIsZc2sLHVsyk0xSimf2xdbxVjKnY6a1eLU7qfPOXfZ8Xn+A/3w4TreXt734f25932P64jXWma1qCzJrC/av8pOX/wM1KqS2FuMapNko8SripNEj1hj98i1do9aB6cGzkY4mxM9A7GzNU4G4qQ3dmrjpHemR9TZPXK73aN2wqmHszvRU55nH851AOdqwLmO4FzH4JyA0wgnA6cZzmk4LXDOwbkApxWOhNMO5zK+r6v2Z+h1wOmEcwPzdGGeHji34fTBuQenH84DOHk4j+EMwnkK5zmcl4me8h4WEntYdt7CGYLzAfOMYJ5ROJ/hFOEEcL7DmYAzCSeEMwVnlrad2dp25mhrx8Rcbf9O58GpgDPf7hEL7B65CM5iOEvgLIWzDM5yOCvgrISzGk4VnBScam3tmFyvrR1TNXA2wdmCebZhnlo4aTg74OyCUw9nD5z9cA7CaYBzFM5xOCftHVON9o55TXBOwTmDeVowz3k4F+G0wZFwLsG5AucanA441+HchHMLTo+9Y94de8fEXTj34fRjnoeY5xGcJ3AG4TyD8wLOKzgFOO/gDMP5CGcEzifcx77gPjYGJ4Azjnl+YJ5fcEI4pX89mUBpbV4it0GMFuWbPqXzLnShC13oQhe60IUudKEL/7swjBI5qcXZw6rkq2bPXKP6jy8K0T981XRITaVELpDmjb+/matnitTC6LGGcXJZVT1mQhnmRSqQXVq9N6AvchVyfGK66O4uFyKdNoWX8WSY/wsnpjJe'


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


def encode18(word):
    """3 bytes of an 18 bit word in the serial boot stream."""
    return bytes([(((word << 6) & 0xC0) | 0x2D) ^ 0xFF,
                  ((word >> 2) & 0xFF) ^ 0xFF,
                  ((word >> 10) & 0xFF) ^ 0xFF])


def bit_loop(speed, timing):
    """Count of the loop that lasts one bit (unext_baud: 2.4 ns per turn)."""
    return int((1 + timing / 100) / speed / 2.4e-9)


def make_stream(speed, timing):
    """The boot stream, with the bit loop of _send1 for this speed."""
    stream = zlib.decompress(base64.b64decode(STREAM))
    before = encode18(0x39b12)  # instruction word followed by the literal unext_baud
    old = before + encode18(bit_loop(460800, 0))
    assert stream.count(old) == 1
    return stream.replace(old, before + encode18(bit_loop(speed, timing)))


def read_chip(serial, name, speed, timing):
    """Boot the chip and return the bytes it sends."""
    want = expected()
    port = open_port(serial, name, speed)
    try:
        port.setRTS(0)
        port.setRTS(1)
        time.sleep(0.05)  # the previous program may have been sending
        port.reset_input_buffer()
        port.write(make_stream(speed, timing))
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
    """Return (chip timing or None, the chip has answered something)."""
    want = expected()
    say('   %d baud' % speed)
    if not any(read_chip(serial, name, speed, 0) for _ in range(ATTEMPTS)):
        say('      no answer')
        return None, False
    best, run, line = [], [], []
    for timing in TIMINGS:
        ok = want in read_chip(serial, name, speed, timing)
        line.append('%+d:%s' % (timing, 'ok' if ok else '-'))
        run = run + [timing] if ok else []
        if len(run) > len(best):
            best = run
    say('      chip timing (%%)     : %s' % ' '.join(line))
    middle = best[len(best) // 2] if best else 0
    answers = [read_chip(serial, name, speed, middle) for _ in range(CHECKS)]
    good = sum(want in data for data in answers)
    # show a wrong answer if there is one
    show_bytes('received', next((data for data in answers if want not in data), answers[0]))
    show_bytes('expected', want)
    say('      %d reads out of %d correct with %+d %%' % (good, CHECKS, middle))
    if len(best) >= MARGIN and good == CHECKS:
        return middle, True
    say('      not reliable at this speed')
    return None, True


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
        if found is not None:
            note = ', but check the port settings (see the GA144 Test output)' if warnings else ''
            # the extension reads the speed and the chip timing in this last line
            say('OK: the GA144 communicates on %s at %d baud, chip timing %+d %%%s'
                % (name, speed, found, note))
            return
    other = ' Try the automatic speed.' if len(speeds) == 1 else ''
    if answered:
        fail('port %s receives data, but it is wrong. '
             'Check the wiring (RX wire) and try again.%s' % (name, other))
    fail('port %s works, but the GA144 does not answer. Check the power, '
         'jumper J26 (IN), USB port A and the RX wire.%s' % (name, other))


if __name__ == '__main__':
    main()
