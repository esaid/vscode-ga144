#!/usr/bin/env python3
"""BMP280 read by examples/i2ctemp.ga (temperature) or i2cpress.ga (and pressure).

  python ga144_bmp280.py COM12 examples/i2cpress_.ga
  python ga144_bmp280.py COM12 examples/i2ctemp_.ga
  python ga144_bmp280.py COM12 examples/i2ctemp_.ga --count 5
  python ga144_bmp280.py COM12 examples/i2ctemp_.ga --ga-tools DIR

Pre-compile examples/i2ctemp.ga first. The GA144 sends the calibration bytes and
the raw measurement, the compensation of the datasheet is computed here.
Quit with Ctrl+C.
"""
import argparse
import sys
import time

import ga144_terminal as terminal


def word16(low, high, signed):
    value = low | (high << 8)
    if signed and value >= 0x8000:
        value -= 0x10000
    return value


def raw20(three):
    """20 bit measure from the registers msb, lsb, xlsb."""
    return (three[0] << 12) | (three[1] << 4) | (three[2] >> 4)


def pressure(calib, raw, celsius):
    """Pascals (BMP280 datasheet, floating point formula), calib = 24 bytes."""
    p1 = word16(calib[6], calib[7], False)
    p2, p3, p4, p5, p6, p7, p8, p9 = [
        word16(calib[i], calib[i + 1], True) for i in range(8, 24, 2)]
    var1 = celsius * 5120.0 / 2.0 - 64000.0
    var2 = var1 * var1 * p6 / 32768.0 + var1 * p5 * 2.0
    var2 = var2 / 4.0 + p4 * 65536.0
    var1 = (p3 * var1 * var1 / 524288.0 + p2 * var1) / 524288.0
    var1 = (1.0 + var1 / 32768.0) * p1
    if var1 == 0:
        return 0.0
    p = (1048576.0 - raw20(raw) - var2 / 4096.0) * 6250.0 / var1
    var1 = p9 * p * p / 2147483648.0
    var2 = p * p8 / 32768.0
    return p + (var1 + var2 + p7) / 16.0


def altitude(pascals):
    """Metres in the standard atmosphere (1013.25 hPa at sea level)."""
    return 44330.0 * (1.0 - (pascals / 101325.0) ** (1.0 / 5.255))


def temperature(calib, raw):
    """Degrees Celsius (BMP280 datasheet, floating point formula)."""
    t1 = word16(calib[0], calib[1], False)
    t2 = word16(calib[2], calib[3], True)
    t3 = word16(calib[4], calib[5], True)
    adc = raw20(raw)
    var1 = (adc / 16384.0 - t1 / 1024.0) * t2
    var2 = (adc / 131072.0 - t1 / 8192.0) ** 2 * t3
    return (var1 + var2) / 5120.0


def decode(frame):
    """Return the text to print for the words received before 999."""
    if len(frame) not in (18, 39):
        return 'trame incomplète (%d mots au lieu de 18 ou 39)' % len(frame)
    size = 6 if len(frame) == 18 else 24  # calibration bytes
    data = 9 + size
    flags = frame[0:6] + frame[6 + size:data]
    if any(flags):
        return 'pas de réponse du capteur (ACK : %s)' % ' '.join(map(str, flags))
    calib = frame[6:6 + size]
    if size == 6:
        return '%.2f °C' % temperature(calib, frame[data:])
    celsius = temperature(calib, frame[data + 3:])
    pascals = pressure(calib, frame[data:data + 3], celsius)
    return '%.2f °C   %.2f hPa   altitude %.0f m (atmosphère standard)' % (
        celsius, pascals / 100.0, altitude(pascals))


class View:
    """Collects the words up to 999, then returns the text to print."""

    def __init__(self):
        self.frame = []

    def feed(self, word):
        if word != 999:
            self.frame.append(word)
            return None
        frame, self.frame = self.frame, []
        return decode(frame)


def listen(port, count):
    """Print the measurements, return False if nothing arrives."""
    decoder = terminal.Decoder()
    view, done, last = View(), 0, time.time()
    while count == 0 or done < count:
        for byte in port.read(1):
            text = decoder.feed(byte)
            if text is None or not text.isdigit():
                continue
            last = time.time()
            out = view.feed(int(text))
            if out is not None:
                print(out, flush=True)
                done += 1
        if time.time() - last > 4:
            return False
    return True


def main():
    parser = argparse.ArgumentParser(description='Température du BMP280')
    parser.add_argument('port')
    parser.add_argument('ga_file')
    parser.add_argument('--count', type=int, default=0,
                        help='nombre de mesures (0 = sans fin)')
    parser.add_argument('--ga-tools', help='dossier qui contient ga_tools')
    args = parser.parse_args()
    if args.ga_tools:
        sys.path.insert(0, args.ga_tools)
    chips = terminal.compile_file(args.ga_file)
    try:
        for _ in range(4):  # the serial boot sometimes fails
            port = terminal.boot(args.port, None, chips)
            try:
                if listen(port, args.count):
                    return
            finally:
                port.close()
            print('rien reçu, nouveau démarrage', flush=True)
        sys.exit('Aucune donnée reçue du GA144.')
    except KeyboardInterrupt:
        pass


if __name__ == '__main__':
    main()
