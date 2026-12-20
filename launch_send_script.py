"""Compile a program with ga, boot it in the GA144 and print what it sends.

  python launch_send_script.py foo_.ga --port COM12 [--speed N --timing P] EXTENSION_DIR

N is the speed of the link. The program is compiled with the serial words of
ga144_autoserial.py, which take the bit time measured by the chip at boot: it works at
any speed and on a chip faster or slower than nominal. A program which cannot use them
(its own 708serial.ga, no room in node 708) is compiled as it is, for N and for the
chip timing P (correction in % of the bits sent by the chip).
ga only compiles here and this script talks to the chip.
"""
import json
import os
import re
import subprocess
import sys
import tempfile
import time

import ga144_autoserial


def ga_path(extension):
    if os.name == 'nt':
        return os.path.join(extension, 'ga144_script', 'windows', 'ga.exe')
    ga = os.path.join(extension, 'ga144_script', 'linux', 'ga')
    # a vsix built on Windows loses the exec bit of the Linux binaries
    if not os.access(ga, os.X_OK):
        os.chmod(ga, os.stat(ga).st_mode | 0o111)
    return ga


def run_ga(ga, ga_file, baud, quiet):
    """Compile with ga. Return the boot stream, or None if the compilation failed."""
    handle, name = tempfile.mkstemp(suffix='.json')
    os.close(handle)
    try:
        out = subprocess.DEVNULL if quiet else None
        code = subprocess.run([ga, ga_file, '--json', '--bootstream', '708', '--baud',
                               str(round(baud)), '--outfile', name],
                              stdout=out, stderr=out).returncode
        if code:
            return None
        with open(name, encoding='utf-8') as data:
            text = data.read()
        if not text:
            sys.exit('Nothing to send: the program is empty.')
        return bytes(json.loads(text)['bootstream']['stream'])
    finally:
        os.remove(name)


def compile_stream(ga, ga_file, speed, timing):
    """Return (boot stream of the program, description of its serial link)."""
    source, reason = ga144_autoserial.transform(ga_file)
    if source is not None:
        # next to the program, for its include files
        handle, name = tempfile.mkstemp(suffix='.ga', prefix='.ga144_send_',
                                        dir=os.path.dirname(os.path.abspath(ga_file)))
        try:
            with os.fdopen(handle, 'w', encoding='utf-8') as out:
                out.write(source)
            stream = run_ga(ga, name, speed, quiet=True)
        finally:
            os.remove(name)
        if stream is not None:
            return stream, ''
        reason = 'it does not compile with the automatic bit time'
    # unext_baud is computed by ga from --baud
    stream = run_ga(ga, ga_file, speed / (1 + timing / 100), quiet=False)
    if stream is None:
        sys.exit(1)
    if reason in ('no 708serial.ga', 'no node 708'):
        return stream, ''
    return stream, ', fixed bit time (%s), chip timing %+d %%' % (reason, timing)


def listen(port):
    """Print the words of 708serial.ga (4 bytes: 0, low, middle, high) until exit (1)."""
    data = b''
    while True:
        data += port.read(max(1, port.in_waiting))
        while data:
            if data[0] == 1:
                print('[exit]', flush=True)
                return 0
            if data[0] != 0:
                print('unknown serial code: %d\nThe PC does not read the chip correctly: '
                      'run Test GA144 (Automatic), then Send again.' % data[0], flush=True)
                return 1
            if len(data) < 4:
                break
            print(int.from_bytes(data[1:4], 'little') & 0x3FFFF, flush=True)
            data = data[4:]


def main():
    args = sys.argv[1:]
    ga = ga_path(args.pop().strip())
    link = {'--port': None, '--speed': 460800, '--timing': 0}
    for option in link:
        if option in args:
            i = args.index(option)
            link[option] = args[i + 1]
            del args[i:i + 2]
    port_name, speed, timing = link['--port'], int(link['--speed']), int(link['--timing'])
    ga_file = os.path.normpath(args[0])

    with open(ga_file, encoding='utf-8', errors='replace') as source:
        two_chips = re.search(r'^\s*chip\s', source.read(), re.MULTILINE)
    try:
        import serial  # pyserial
    except ImportError:
        serial = None
        print('pyserial is missing (python -m pip install pyserial): '
              'the chip timing is not used.', flush=True)
    if two_chips or not serial:
        # the json of ga has one chip only: let ga do everything
        sys.exit(subprocess.run([ga, ga_file, '--port', port_name, '--baud', str(speed)]).returncode)

    stream, link_note = compile_stream(ga, ga_file, speed, timing)
    try:
        with serial.Serial(port_name, speed) as port:
            port.setRTS(0)  # reset the chip
            port.setRTS(1)
            time.sleep(0.05)  # the previous program may have been sending
            port.reset_input_buffer()
            port.write(stream)
            port.flush()
            print('%s sent on %s at %d baud%s'
                  % (os.path.basename(ga_file), port_name, speed, link_note), flush=True)
            sys.exit(listen(port))
    except serial.SerialException as e:
        sys.exit('Exception: %s' % e)
    except KeyboardInterrupt:
        pass


if __name__ == '__main__':
    main()
