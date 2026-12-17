#!/usr/bin/env python3
r"""Minimal terminal for a GA144 kit running 708serial.ga / 708recv.ga.

  pip install pyserial          (ga_tools must be importable too, see below)
  python ga144_terminal.py COM12 examples/fibonacci_key.ga
  python ga144_terminal.py /dev/ttyUSB0 examples/fibonacci_key.ga
  python ga144_terminal.py COM12 examples/fibonacci_key.ga --ga-tools DIR

The program is booted and the terminal runs on the same open port. This is
required: ga_tools resets the GA144 with RTS, and closing/reopening the port
drops RTS, which resets the chip and loses the program.
(so do not use ga --no-listen followed by another program)

- keys typed here are sent as bytes to node 708 (read by recv, see 708recv.ga)
- words sent by node 708 with send (4 bytes: wordcode 0, lower8, middle8,
  upper2) are decoded and printed; wordcode 1 (exit) prints [exit]
- with --words, type numbers (decimal or 0x..) then Enter: each one is sent as
  an 18 bit word (3 bytes), read by recv18 (Libraries/async.ga)
- with --speed N, the link runs at N baud instead of 460800 (the program is compiled
  for this speed). --timing P makes the bits sent by the chip P % longer, for a chip
  faster than its nominal speed. ga144_test.py finds both values.
- DIR is the folder that contains the ga_tools package (github.com/mschuldt/ga-tools)
- a program with a comment line "\ terminal: bmp280" has its words shown in
  clear by ga144_bmp280.py (degrees) instead of raw numbers
Quit with Ctrl+C.
"""
import os
import sys
import threading
import time

BAUD = 460800

INSTALL_HELP = """Missing python package (%s). Install ga_tools and pyserial with:

  python -m pip install https://github.com/mschuldt/ga-tools/archive/refs/heads/master.zip

then click Terminal again. (python used here: %s)"""


def die(message):
    """Print a message and keep the window open, a closing VS Code terminal hides it."""
    print(message)
    try:
        input('Press Enter to close')
    except (EOFError, KeyboardInterrupt):
        pass
    sys.exit(1)


try:
    import serial  # pyserial
except ImportError:
    die(INSTALL_HELP % ('pyserial', sys.executable))


class Decoder:
    """Decodes the byte stream produced by 708serial.ga send / exit."""

    def __init__(self):
        self.buf = []

    def feed(self, b):
        """Feed one byte, return a string to print or None."""
        if not self.buf:
            if b == 1:
                return '[exit]'
            if b != 0:
                return 'unknown serial code: %d' % b
            self.buf = [b]
            return None
        self.buf.append(b)
        if len(self.buf) < 4:
            return None
        _, lo, mid, hi = self.buf
        self.buf = []
        return str(lo | (mid << 8) | ((hi & 3) << 16))


def encode18(word):
    """3 bytes of an 18 bit word for the ROM 18ibits of node 708 (the format of
    the serial boot stream)."""
    word &= 0x3FFFF
    return bytes([(((word << 6) & 0xC0) | 0x2D) ^ 0xFF,
                  ((word >> 2) & 0xFF) ^ 0xFF,
                  ((word >> 10) & 0xFF) ^ 0xFF])


def send_words(port):
    """Read numbers, one or more per line, send them as 18 bit words."""
    while True:
        try:
            line = input()
        except EOFError:
            return
        for text in line.split():
            try:
                value = int(text, 0)
            except ValueError:
                print('not a number: %s' % text)
                continue
            port.write(encode18(value))
            port.flush()


def compile_file(ga_file, speed=BAUD, timing=0):
    """Compile ga_file with ga_tools, return the chips.
    The serial words of node 708 take the bit time measured by the chip (see
    ga144_autoserial.py). A program which cannot use them is compiled as it is, for
    speed and timing (correction in % of the bit duration, unext_baud)."""
    try:
        import ga_tools
    except ImportError:
        die(INSTALL_HELP % ('ga_tools', sys.executable))
    import contextlib
    import io
    import ga144_autoserial
    ga_tools.optimize_0(True)
    ga_tools.optimize_plus(True)
    path = os.path.abspath(ga_file)
    source, _ = ga144_autoserial.transform(path)
    os.chdir(os.path.dirname(path))  # for include files
    if source is not None:
        ga_tools.clear_chips()
        ga_tools.set_baud(speed)
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                ga_tools.include_string(source, path)
                ga_tools.do_compile()
                chips = list(ga_tools.get_chips().values())
                if len(chips[0].node(708).assemble()) <= 64:
                    return chips
        except (Exception, SystemExit):
            pass  # compiled again as it is, which also shows the real error
    ga_tools.clear_chips()
    ga_tools.set_baud(speed / (1 + timing / 100))
    ga_tools.include_file(os.path.basename(path))
    ga_tools.do_compile()
    return list(ga_tools.get_chips().values())


def boot(port_name, ga_file, chips=None, speed=BAUD, timing=0):
    """Boot ga_file (or the chips already compiled), return the open serial port."""
    if chips is None:
        chips = compile_file(ga_file, speed, timing)
    import ga_tools
    ga = ga_tools.GA144Serial(chips, port_name, speed)
    # stop the previous program, it may be sending, and forget what it has sent
    ga.serial.setRTS(0)
    ga.serial.setRTS(1)
    time.sleep(0.05)
    ga.serial.reset_input_buffer()
    ga.write_bootstream('708')
    ga.serial.timeout = 0.1
    return ga.serial


# "\ terminal: name" in the program -> module whose View class formats the words
VIEWS = {'bmp280': 'ga144_bmp280', 'inmp441': 'ga144_inmp441',
         'spectre': 'ga144_spectre'}


def find_view(ga_file):
    """Return the formatter asked by the program, or None for raw numbers."""
    with open(ga_file, encoding='utf-8', errors='replace') as source:
        for line in source:
            words = line.split()
            if words[:2] == ['\\', 'terminal:'] and words[2:3] and words[2] in VIEWS:
                return __import__(VIEWS[words[2]]).View()
    return None


def reader(port, stop, view=None):
    dec = Decoder()
    while not stop.is_set():
        data = port.read(1)
        if data:
            out = dec.feed(data[0])
            if view and out is not None and out.isdigit():
                out = view.feed(int(out))
            if out is not None:
                print(out, flush=True)


def keys():
    """Yield typed characters one by one (no Enter needed)."""
    try:
        import msvcrt
        while True:
            yield msvcrt.getwch()
    except ImportError:
        import termios
        import tty
        fd = sys.stdin.fileno()
        old = termios.tcgetattr(fd)
        try:
            tty.setcbreak(fd)
            while True:
                yield sys.stdin.read(1)
        finally:
            termios.tcsetattr(fd, termios.TCSADRAIN, old)


def main():
    args = sys.argv[1:]
    if '--ga-tools' in args:
        i = args.index('--ga-tools')
        sys.path.insert(0, args[i + 1])
        del args[i:i + 2]
    link = {'--speed': BAUD, '--timing': 0}
    for option in link:
        if option in args:
            i = args.index(option)
            try:
                link[option] = int(args[i + 1])
            except (IndexError, ValueError):
                die(option + ' needs a number, for example --speed 921600 --timing 4')
            del args[i:i + 2]
    speed, timing = link['--speed'], link['--timing']
    if speed <= 0 or not -50 < timing < 50:
        die('--speed or --timing out of range')
    words = '--words' in args
    if words:
        args.remove('--words')
    if len(args) != 2:
        print(__doc__)
        sys.exit(1)
    try:
        view = find_view(args[1])  # before boot, which changes directory
        port = boot(args[0], args[1], speed=speed, timing=timing)
    except serial.SerialException as e:
        die('Cannot open %s: %s\n"Access denied" means another program already has the '
            'port open (ga --port still listening, another terminal, a serial monitor). '
            'Close it and retry; administrator rights do not help.' % (args[0], e))
    except Exception:
        import traceback
        die('Compile or boot failed:\n' + traceback.format_exc())
    stop = threading.Event()
    threading.Thread(target=reader, args=(port, stop, view), daemon=True).start()
    print('booted %s on %s at %d baud, type %s (Ctrl+C to quit)'
          % (args[1], args[0], speed, 'numbers and Enter' if words else 'keys'))
    try:
        if words:
            send_words(port)
            return
        for ch in keys():
            if ch == '\x03':  # Ctrl+C is a normal character in raw mode
                break
            port.write(bytes([ord(ch) & 0xff]))
    except KeyboardInterrupt:
        pass
    finally:
        stop.set()
        port.close()


if __name__ == '__main__':
    main()
