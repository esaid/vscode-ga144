#!/usr/bin/env python3
"""Write examples/ganglia.ga: a surface of Ganglia Mark 2 (AN017) on the Host chip of an EVB002.

  python source_python/gen_ganglia.py [--poll] > examples/ganglia.ga

--poll: every ganglion has its own idle loop (polls io, reads ONE port) instead of the ROM `warm` (examples/ganglia_poll.ga).

The ganglion program is written here in ga-tools (same frame format as the application note: focusing
call, call to `pump`, reply count - 1, payload count - 1, path words e- ---- nnnn nnnn nndd, payload).
Each ganglion has a table of four `call <port>` words (E W N S, directions 0 1 2 3) at address 0, whose
low 9 bits are also the port address used as B. The words depend on the node (ports) and on the
address of `pump`, so they are computed here with ga_tools.
"""
import sys
from ga_tools import defs
from ga_tools.assembler import compile_string

GANGLIA = [601, 602, 603, 604, 502]
TARGETS = [605, 402]
SOURCE = 701
POLL = '--poll' in sys.argv

CODE = """\
: aim dup 3 and b! @b dup b! !b @CALLPUMP@ ;
: path dup !b -if drop ; then drop @ path ;
: payload pop for @ !b unext pop for @b ! unext ;
: whither 0x3FFFC + aim !b pop !b pop !b path payload ;
: deliver aim drop pop drop pop drop payload ;
: turn @ dup 0xFFC and if drop whither ; then drop -if deliver ; then drop turn ;
: pump pop a! @ dup push @ dup push push push turn ;
: main warm
"""


MASK = {0x145: 0x200, 0x175: 0x800, 0x115: 0x2000, 0x1D5: 0x8000}   # port address -> bit of io (neighbour writing)


def poll_code(code, coord, senders):
    """ganglion code with its own idle loop instead of the ROM `warm` (multiport read hazard, see
    gen_ganglia_croise4.py --poll): reads io, finds the neighbour that is writing and jumps into that ONE port.
    `pump` drops the return address of the focus call so that the end of a frame returns into the loop."""
    body = (': go push ;\n: try push over and if drop drop pop go idle ; then drop pop drop ;\n: idle io b! @b')
    north, east, south, west = defs.node_ports(coord)
    # only the neighbours that can send a frame (the source or another ganglion) are polled: 4 ports do not fit in 64 words
    for nb, pa in ((coord + 100, north), (coord + 1, east), (coord - 100, south), (coord - 1, west)):
        if nb in senders:
            body += ' 0x%X 0x%X try' % (MASK[pa], pa)
    body += ' drop idle ;\n: main idle\n'
    return code.replace(': pump pop a!', ': pump pop a! pop drop').replace(': main warm\n', body)


def port_call(coord, d):
    north, east, south, west = defs.node_ports(coord)
    return 0x12000 | (east, west, north, south)[d]


def table(coord):
    return ': tbl ' + ' '.join(', %d' % port_call(coord, d) for d in range(4)) + '\n'


def main():
    # pass 1: address of pump
    text = ''.join('node %d\n%s%s\n' % (c, table(c), CODE.replace('@CALLPUMP@', '0x12000'))
                   for c in GANGLIA[:1])
    chips = compile_string('chip x\n' + text)
    pump = chips['x'].node(GANGLIA[0]).symbols['pump'].word_addr
    callpump = 0x12000 | pump
    node = chips['x'].node(GANGLIA[0])
    w = lambda *ops: node.asm_word(tuple(ops))
    SETA, STORE, FETCH = w('@p', 'a!', '.', '.'), w('@p', '!+', '.', '.'), w('@+', '!p', '.', '.')
    E, W, N, S = 0, 1, 2, 3
    seg = lambda n, d, last=False: (0x20000 if last else 0) | (n << 2) | d
    focus = port_call(SOURCE, 2) if False else 0x12000 | defs.node_ports(SOURCE)[2]   # south port of 701

    def frame(path, payload, rc=0):
        return [focus, callpump, rc, len(payload) - 1] + path + payload

    f1 = frame([seg(3, E, True)], [SETA, 2, FETCH])                        # read RAM[2] of 605
    f2 = frame([seg(1, E), seg(1, S, True)], [SETA, 1, FETCH])             # turn: E 1, S 1 -> read RAM[1] of 402
    f3 = frame([seg(3, E, True)], [SETA, 10, STORE, 777, SETA, 10, FETCH])  # write 777, read back
    frames = [f1, f2, f3]
    out = ['chip host',
           '\\ Surface of Ganglia Mark 2 (AN017), written by source_python/gen_ganglia.py. Host chip, one chip',
           '\\ only (python ga144_target.py COM8 COM10 examples/ganglia_.ga --both).',
           '\\ Node 701 sends 3 Ganglion frames to node 601 and prints the replies through 702..707 and 708:',
           '\\   1. path E3 (601 602 603 604), delivery to node 605: read RAM[2]            -> 333',
           '\\   2. path E1, S1 (601 602 502), delivery to node 402 (a turn): read RAM[1]   -> 222',
           '\\   3. same path as 1: write 777 at RAM[10] of 605 then read it back         -> 777',
           '\\ The nodes 605 and 402 have no code but `warm` and a table of values at address 0.',
           '\\ "chip host" must be the first line of the file.']
    for c in GANGLIA:
        out.append('node %d' % c)
        code = poll_code(CODE, c, set(GANGLIA) | {SOURCE}) if POLL else CODE
        out.append(table(c) + code.replace('@CALLPUMP@', '0x%X' % callpump))
    for c in TARGETS:
        out.append('node %d\n: dat , 111 , 222 , 333 , 444\n: main warm\n' % c)
    # source
    data = ': fr ' + '\n    '.join(', %d' % x for x in sum(frames, [])) + '\n'
    a2 = len(f1)
    a3 = a2 + len(f2)
    out.append('node %d\n%s: rx south a! @ east b! !b south b! ;\n'
               ': main east b! 111 !b south b! 0 a! %d for @+ !b next east b! 150 !b south b! rx\n'
               '    %d a! %d for @+ !b next rx\n    %d a! %d for @+ !b next rx\n'
               % (SOURCE, data, len(f1) - 1, a2, len(f2) - 1, a3, len(f3) - 1))
    out.append('node 702-707\nwire west east\n')
    out.append('node 708\n: send 0 _send8 drop _send8 _send8\n: _send8 0 _send1 7 for dup _send1 2/ next 1\n'
               ': _send1 1 and 3 or !b 960 for unext ;\n: exit 1 _send8 ;\n'
               ': main io b! west a! 4 for @ send drop next exit halt\n: halt halt\n')
    sys.stdout.write('\n'.join(out))


if __name__ == '__main__':
    main()
