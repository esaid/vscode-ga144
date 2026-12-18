#!/usr/bin/env python3
"""Boot the HOST chip of an EVB002 and read what the TARGET chip sends.

  python ga144_target.py COM8 COM10 examples/target_sync_.ga [--listen N] [--timing P] [--time] [--both]
                         [--ga-tools DIR]

COM8 is USB port A (Host, node 708), COM10 USB port C (Target, node 708). The source has
two chips, "chip host" as the very FIRST line of the file (a comment before it makes ga_tools
create a third, empty chip) and "chip target". The stream is the `708-300` one of ga_tools:
the Host chip loads a small loader, node 500 resets the Target (jumper J22 pin 1), node 300
sends the Target its program over the synchronous link (jumpers J34 and J35). Nothing is
written to the flash, only the RAM of the two chips.

The Target is not booted by the PC, so nobody measures its bit time: it keeps the fixed one
(unext_baud, 460800 by default). --timing P (in %) lengthens the bits if the chip is fast.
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
    if sorted(c.name for c in chips) != ['host', 'target']:
        sys.exit('the source must define exactly the chips "host" and "target", got %s '
                 '(is "chip host" the first line?)' % [c.name for c in chips])

    # listen on the Target port first: it must not miss the first words
    target = serial.Serial(target_port, BAUD, timeout=0.1)
    target.reset_input_buffer()
    ga = ga_tools.GA144Serial(chips, host_port, BAUD)
    print('boot of the Host on %s, the Target is loaded by the Host, listening on %s'
          % (host_port, target_port), flush=True)
    ga.write_bootstream('708-300')

    t0 = time.time()
    end = t0 + listen
    host = ga.serial
    host.timeout = 0.01
    link = {'Target': [target, []], 'Host': [host, []]} if both else {'Target': [target, []]}
    raw = 0
    while time.time() < end:
        for name, (port, buf) in link.items():
            d = port.read(1)
            if not d:
                continue
            raw += 1
            tag = (name + ': ') if both else ''
            when = ('%6.2f s  ' % (time.time() - t0)) if stamp else ''
            if not buf and d[0] == 1:
                print(when + tag + '[exit]', flush=True)
            elif not buf and d[0] != 0:
                print(when + tag + 'unknown serial code %d' % d[0], flush=True)
            else:
                buf.append(d[0])
                if len(buf) == 4:
                    print(when + tag + str(buf[1] | (buf[2] << 8) | ((buf[3] & 3) << 16)), flush=True)
                    del buf[:]
    if not raw:
        print('nothing received on %s in %g s' % (' or '.join(link), listen))
    target.close()
    ga.serial.close()


if __name__ == '__main__':
    main()
