#!/usr/bin/env python3
"""Drive the RTS line of the serial port by hand, to see how it resets the GA144.

  python ga144_rts.py COM12

Nothing is sent to the chip and the flash is not written. Type a command then
Enter, and watch the LED:
  1   RTS on          (pyserial setRTS(True))
  0   RTS off         (pyserial setRTS(False))
  p   short pulse     off 10 ms then on
  P   long pulse      off 1 s then on
  q   close the port and quit
"""
import sys
import time

try:
    import serial  # pyserial
except ImportError:
    sys.exit('pyserial missing: python -m pip install pyserial')


def pulse(port, seconds):
    port.rts = False
    time.sleep(seconds)
    port.rts = True


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    port = serial.Serial(sys.argv[1], 460800)    # opening the port sets RTS on
    print(__doc__)
    print('port open, RTS on: is the LED flashing ?')
    try:
        while True:
            c = input('> ').strip()
            if c in ('0', '1'):
                port.rts = c == '1'
                print('RTS', 'on' if port.rts else 'off')
            elif c in ('p', 'P'):
                pulse(port, 0.01 if c == 'p' else 1.0)
                print('pulse done, RTS on')
            elif c == 'q':
                break
    except (EOFError, KeyboardInterrupt):
        pass
    finally:
        port.close()
        print('port closed: is the LED still flashing ?')


if __name__ == '__main__':
    main()
