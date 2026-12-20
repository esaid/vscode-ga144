#!/usr/bin/env python3
"""Write examples/relay_conflit.ga: does the multiport hazard of the ROM `warm` also hit `relay` packets? (Host chip)

  python source_python/gen_relay_conflit.py [--attente W] [--poll] [--seul 12] [--depart W] > examples/relay_conflit.ga

Node R = 704 is the LAST node of a relay chain (hops = 0): it waits in `warm`, receives packets
[a relay] [hops = 0] [size - 1 = 1] [@p !b] [v] and executes the body, which writes v to its B (east -> 705 -> 706 -> 707 -> 708).
Two sources send a packet to R at the same time, by two different ports:
  source 1 = node 703 (R west port), v = 111          source 2 = node 604 (R south port), v = 222
Both start after a long wait (--depart, default 500 x 262143 turns = 0.3 s: a source that already runs makes the nodes loaded
after it silent). R itself is busy for W x 262143 turns (--attente, default 0) before its first `warm`: with W = 1500 (0.9 s)
both writers are blocked on R's ports when R starts to listen, which is the multiport read hazard of multiport.ga.
--poll: R does not use `warm` but an idle loop that reads io and jumps into ONE port (`push ;`, see gen_ganglia_croise4.py).
`relay` itself pops its return address as A (the port), so unlike a Ganglia frame nothing has to be dropped. The idle loop reads
io through A (`io a! @`), NOT through B: in a relay chain B is set once to the next node and must survive.
The Host 708 prints the two values (111 222 in any order, [exit]); --seul 1 or 2 sends one packet only, --seul D sends both packets from source 703 (same port).
RESULT: with warm and R held, the two writers give garbage (238); with the idle loop the first packet is served and the second one by ANOTHER
port never is: `relay` ends with `a push a! ;`, i.e. the node goes on executing from the port that fed it (with warm that was the
multiport idle). Two packets by the SAME port pass with the loop (--seul D).
"""
import sys

ARGV = sys.argv


def opt(name, default):
    return int(ARGV[ARGV.index(name) + 1]) if name in ARGV else default


def main():
    from ga_tools import defs
    wait = opt('--attente', 0)
    depart = opt('--depart', 500)
    poll = '--poll' in ARGV
    seul = ARGV[ARGV.index('--seul') + 1] if '--seul' in ARGV else '12'
    mask = {0x145: 0x200, 0x175: 0x800, 0x115: 0x2000, 0x1D5: 0x8000}
    north, east, south, west = defs.node_ports(704)
    out = ['chip host',
           '\\ Do two relay packets that wait together at the same node corrupt each other like Ganglia frames do?',
           '\\ Written by source_python/gen_relay_conflit.py (R = 704 held %d x 262143 turns, %s). Sources 703 (111) and 604 (222).' % (
               wait, 'own idle loop that reads ONE port' if poll else 'ROM warm'),
           '\\ "chip host" must be the first line of the file.',
           '']
    # receiving node
    hold = ('%d for 262143 for unext next ' % wait) if wait > 0 else ''
    if poll:
        body = ': go push ;\n: try push over and if drop drop pop go idle ; then drop pop drop ;\n: idle io a! @'
        for pa in (west, south):
            body += ' 0x%X 0x%X try' % (mask[pa], pa)
        body += ' drop idle ;\n'
        out.append('node 704\n%s: main east b! %sidle\n' % (body, hold))
    else:
        out.append('node 704\n: main east b! %swarm\n' % hold)
    # sources: same words as relayled.ga
    def source(node, port, v, w=None):
        pk = lambda x: '>relay 0 ! 1 ! %d >store' % x
        return ('node %d\n: >relay @p ! ;\n    .. a relay ..\n: >store ( v - ) @p ! ! ;\n    .. @p !b ..\n'
                ': main %d for 262143 for unext next %s a! %s halt\n: halt halt\n'
                % (node, depart, port, pk(v) + ((' ' + pk(w)) if w else '')))
    if seul == 'D':     # both packets from the SAME source 703 (same port of R)
        out.append(source(703, 'east', 111, 222))
        seul = '12'
    else:
        if '1' in seul:
            out.append(source(703, 'east', 111))
        if '2' in seul:
            out.append(source(604, 'north', 222))
    out.append('node 705-707\nwire west east\n')
    out.append('node 708\n: send 0 _send8 drop _send8 _send8\n: _send8 0 _send1 7 for dup _send1 2/ next 1\n'
               ': _send1 1 and 3 or !b 960 for unext ;\n: exit 1 _send8 ;\n'
               ': main io b! west a! %d for @ send drop next exit halt\n: halt halt\n' % (len(seul) - 1))
    sys.stdout.write('\n'.join(out))


if __name__ == '__main__':
    main()
