#!/usr/bin/env python3
"""Boot the HOST chip of an EVB002 and read what the TARGET chip sends.

  python ga144_target.py COM8 COM10 examples/target_sync_.ga [--listen N] [--timing P] [--time] [--both]
                         [--reset-target]
                         [--ga-tools DIR]

COM8 is USB port A (Host, node 708), COM10 USB port C (Target, node 708). The source has
two chips, "chip host" as the very FIRST line of the file (a comment before it makes ga_tools
create a third, empty chip) and "chip target". The stream is the `708-300` one of ga_tools:
the Host chip loads a small loader, node 500 resets the Target (jumper J22 pin 1), node 300
sends the Target its program over the synchronous link (jumpers J34 and J35). Nothing is
written to the flash, only the RAM of the two chips.

The Target is not booted by the PC, so nobody measures its bit time: it keeps the fixed one
(unext_baud, 460800 by default). --timing P (in %) lengthens the bits if the chip is fast.
With only "chip host" in the file the stream is the plain `708` one (the Host program then
loads the Target itself, e.g. through the SERDES, see examples/target_serdes_boot.ga).
--reset-target pulses RTS of the Target port before booting the Host (see below).
--both also decodes what node 708 of the Host sends back on its own port (used by the
SERDES test, where the result comes back to the Host). The words sent by node 708 of the Target (708serial.ga, 4 bytes each, 1 = exit) are
printed.
"""
import os
import sys
import time

BAUD = 460800

try:
    import serial
except ImportError:
    sys.exit('pyserial missing: python -m pip install pyserial')


def take(args, option, default, cast=int):
    if option in args:
        i = args.index(option)
        try:
            value = cast(args[i + 1])
        except (IndexError, ValueError):
            sys.exit(option + ' needs a value')
        del args[i:i + 2]
        return value
    return default


def main():
    args = sys.argv[1:]
    if '--ga-tools' in args:
        i = args.index('--ga-tools')
        sys.path.insert(0, args[i + 1])
        del args[i:i + 2]
    listen = take(args, '--listen', 10.0, float)
    timing = take(args, '--timing', 0)
    both = '--both' in args
    if both:
        args.remove('--both')
    reset_target = '--reset-target' in args
    if reset_target:
        args.remove('--reset-target')
    stamp = '--time' in args
    if stamp:
        args.remove('--time')
    if len(args) != 3:
        print(__doc__)
        sys.exit(1)
    host_port, target_port, source = args
    try:
        import ga_tools
    except ImportError:
        sys.exit('ga_tools missing: python -m pip install '
                 'https://github.com/mschuldt/ga-tools/archive/refs/heads/master.zip')

    # The loader of ga_tools (nodes 608..600, 500, 400, 300 of the Host) ends in garbage, so those nodes
    # never read the later frames of the Host program: a source that defines code in one of them (such as
    # node 300 or 400 of examples/bridge.ga) left the Host silent. `warm` (ROM) makes them wait again.
    from ga_tools import bootstream
    if 'unext warm' not in bootstream.host_loader_code:
        bootstream.host_loader_code = bootstream.host_loader_code.replace(
            'for @ !b unext', 'for @ !b unext warm').replace(
            'for @ send next', 'for @ send next warm')
    ga_tools.clear_chips()
    ga_tools.optimize_0(True)
    ga_tools.optimize_plus(True)
    ga_tools.set_baud(BAUD / (1 + timing / 100))
    cwd = os.getcwd()
    os.chdir(os.path.dirname(os.path.abspath(source)))
    try:
        ga_tools.include_file(os.path.basename(source))
        ga_tools.do_compile()
    finally:
        os.chdir(cwd)
    chips = list(ga_tools.get_chips().values())
    names = sorted(c.name for c in chips)
    host_only = names == ['host']
    if names != ['host', 'target'] and not host_only:
        sys.exit('the source must define exactly the chips "host" and "target" (or only '
                 '"host"), got %s (is "chip host" the first line?)' % [c.name for c in chips])

    # Both ports are read by threads started BEFORE the boot, so that each byte gets the time
    # at which it arrived (the program of the Host runs while write_bootstream still waits).
    import threading
    target = serial.Serial(target_port, BAUD, timeout=0)
    if reset_target:
        # RTS of USB port C resets the Target: needed before a new run when the previous
        # program left the Target sending noise on the SERDES (node 701 of the Host would
        # execute it while it boots).
        target.dtr = False
        for level in (False, True):   # RTS on = the chip runs, off = held in reset
            target.rts = level
            time.sleep(0.3)
    target.reset_input_buffer()
    ga = ga_tools.GA144Serial(chips, host_port, BAUD)
    host = ga.serial
    ports = {'Target': target, 'Host': host} if both else {'Target': target}
    got = {name: [] for name in ports}
    running = [True]

    def reader(name, port):
        while running[0]:
            n = port.in_waiting
            if n:
                now = time.time()
                got[name].extend((now, b) for b in port.read(n))
            else:
                time.sleep(0.0002)

    t0 = time.time()
    threads = []
    for name, port in ports.items():
        th = threading.Thread(target=reader, args=(name, port), daemon=True)
        th.start()
        threads.append(th)
    print('boot of the Host on %s, %s, listening on %s'
          % (host_port, 'only the Host chip is booted' if host_only
             else 'the Target is loaded by the Host', target_port), flush=True)
    ga.write_bootstream('708' if host_only else '708-300')
    time.sleep(max(0.0, t0 + listen - time.time()))
    running[0] = False
    for th in threads:
        th.join()

    events = []
    for name, data in got.items():
        buf = []
        for when, byte in data:
            tag = (name + ': ') if both else ''
            if not buf and byte == 1:
                events.append((when, tag + '[exit]'))
            elif not buf and byte != 0:
                events.append((when, tag + 'unknown serial code %d' % byte))
            else:
                buf.append(byte)
                if len(buf) == 4:
                    events.append((when, tag + str(buf[1] | (buf[2] << 8) | ((buf[3] & 3) << 16))))
                    buf = []
    raw = sum(len(d) for d in got.values())
    if os.environ.get('GA_DEBUG'):
        for name, data in got.items():
            print(name, len(data), 'bytes', bytes(b for _, b in data[:24]).hex())
    for when, text in sorted(events, key=lambda e: e[0]):
        print((('%8.3f s  ' % (when - t0)) if stamp else '') + text, flush=True)
    if not raw:
        print('nothing received on %s in %g s' % (' or '.join([host_port, target_port] if both else [target_port]), listen))
    target.close()
    ga.serial.close()


if __name__ == '__main__':
    main()
