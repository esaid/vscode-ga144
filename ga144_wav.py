#!/usr/bin/env python3
"""Record the INMP441 microphone through the SRAM of the GA144 (examples/i2srec.ga).

  python ga144_wav.py COM12 examples/i2srec_.ga
  python ga144_wav.py COM12 examples/i2srec_.ga -o voix.wav --normalise
  python ga144_wav.py COM12 examples/i2srec_.ga --normalise --coupe 200
  python ga144_wav.py COM12 examples/i2srec_.ga --ga-tools DIR

Pre-compile examples/i2srec.ga first. Speak when "Parlez" is shown (about 4 s).
The sample rate written in the file is the one measured during the recording.
"""
import argparse
import array
import math
import os
import sys
import time
import wave

import ga144_terminal as terminal

START = 0x2AAAA  # recording starts
DATA = 0x15555  # the samples follow
COUNT = 65536


def receive(port):
    """Return (samples, sample rate), or None if nothing arrives."""
    decoder = terminal.Decoder()
    samples = array.array('h')
    started, rate, last = None, None, time.time()
    while len(samples) < COUNT:
        data = port.read(port.in_waiting or 1)
        if data:
            last = time.time()
        elif time.time() - last > (8 if started else 4):
            return None
        for byte in data:
            text = decoder.feed(byte)
            if text is None or not text.isdigit():
                continue
            word = int(text)
            if started is None:
                if word == START:
                    started = time.time()
                    print('Parlez (4 secondes)...', flush=True)
            elif rate is None:
                if word == DATA:
                    rate = COUNT / (time.time() - started)
                    print('Transfert (6 secondes)...', flush=True)
            elif len(samples) < COUNT:
                value = word & 0xFFFF
                samples.append(value - 0x10000 if value & 0x8000 else value)
    return samples, rate


def highpass(samples, rate, cutoff=40.0):
    """Remove the slow drift of the microphone (first order high pass)."""
    k = math.exp(-2 * math.pi * cutoff / rate)
    out = array.array('h')
    previous, y = samples[0], 0.0
    for x in samples:
        y = k * (y + x - previous)
        previous = x
        out.append(max(-32768, min(32767, int(round(y)))))
    return out


def save(path, samples, rate):
    if sys.byteorder == 'big':
        samples = array.array('h', samples)
        samples.byteswap()
    with wave.open(path, 'wb') as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(int(round(rate)))
        out.writeframes(samples.tobytes())


def main():
    parser = argparse.ArgumentParser(description='Enregistrement du micro INMP441')
    parser.add_argument('port')
    parser.add_argument('ga_file')
    parser.add_argument('-o', '--output', default='micro.wav')
    parser.add_argument('--normalise', action='store_true',
                        help='amplifie le son au maximum')
    parser.add_argument('--coupe', type=float, metavar='HZ',
                        help='retire plus de graves, par exemple 200')
    parser.add_argument('--brut', action='store_true',
                        help='aucun filtre sur le PC (pour i2sfilt)')
    parser.add_argument('--ga-tools', help='dossier qui contient ga_tools')
    args = parser.parse_args()
    if args.ga_tools:
        sys.path.insert(0, args.ga_tools)
    output = os.path.abspath(args.output)  # compile_file changes the directory
    chips = terminal.compile_file(args.ga_file)
    for _ in range(4):  # the serial boot sometimes fails
        port = terminal.boot(args.port, None, chips)
        try:
            result = receive(port)
        finally:
            port.close()
        if result:
            break
        print('rien reçu, nouveau démarrage', flush=True)
    else:
        sys.exit('Aucune donnée reçue du GA144.')
    samples, rate = result
    if not args.brut:
        samples = highpass(samples, rate)
    if args.coupe:  # second order, 12 dB per octave below this frequency
        samples = highpass(highpass(samples, rate, args.coupe), rate, args.coupe)
    peak = max(max(samples), -min(samples))
    clipped = sum(1 for s in samples if abs(s) >= 32000)
    if args.normalise and peak:
        samples = array.array('h', (s * 32000 // peak for s in samples))
    save(output, samples, rate)
    print('%s : %d échantillons, %.0f éch/s, crête %d / 32767, %d saturés' % (
        output, len(samples), rate, peak, clipped))


if __name__ == '__main__':
    main()
