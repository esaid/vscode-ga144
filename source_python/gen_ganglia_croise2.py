#!/usr/bin/env python3
"""Write examples/ganglia_croise2.ga: two Ganglia Mark 2 (AN017) paths from TWO sources that cross at node 505.

  python source_python/gen_ganglia_croise2.py [--delai D] [--hold H] > examples/ganglia_croise2.ga

Host chip. Two independent sources, so the two frames are really in flight together (one source cannot send
two frames: its ganglion waits for the reply, which would block the source writing the next frame).
  A (source 701, enters 601): S1, E4 -> ganglia 601 501 502 503 504 505, delivery to 506 (RAM[2] -> 333)
  B (source 705, enters 605): S2     -> ganglia 605 505 405,             delivery to 305 (RAM[2] -> 555)
Node 505 is crossed by A going east and by B going south.
701 writes 111 to the east, the wire nodes 702..704 carry it to 705 which starts B at once (trigger), while
701 waits D turns of `for unext` (about 2.3 ns each) before sending A: sweeping D moves A relative to B.
705 then forwards 111, the reply of A (read from 701) and the reply of B to 708, which prints 111 333 555.
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gen_ganglia import CODE, table
from ga_tools import defs
from ga_tools.assembler import compile_string

GANGLIA = [601, 501, 502, 503, 504, 505, 605, 405]
DATA = {506: '111 , 222 , 333', 305: '111 , 444 , 555'}


def main():
    delai = int(sys.argv[sys.argv.index('--delai') + 1]) if '--delai' in sys.argv else 0
    text = 'chip x\nnode %d\n%s%s\n' % (GANGLIA[0], table(GANGLIA[0]), CODE.replace('@CALLPUMP@', '0x12000'))
    node = compile_string(text)['x'].node(GANGLIA[0])
    callpump = 0x12000 | node.symbols['pump'].word_addr
    w = lambda *ops: node.asm_word(tuple(ops))
    SETA, FETCH = w('@p', 'a!', '.', '.'), w('@+', '!p', '.', '.')
    E, W, N, S = 0, 1, 2, 3
    seg = lambda n, d, last=False: (0x20000 if last else 0) | (n << 2) | d

    def frame(src, path, payload, rc=0):
        return [0x12000 | defs.node_ports(src)[2], callpump, rc, len(payload) - 1] + path + payload

    fa = frame(701, [seg(1, S), seg(4, E, True)], [SETA, 2, FETCH])
    hold = int(sys.argv[sys.argv.index('--hold') + 1]) if '--hold' in sys.argv else 0
    fb = frame(705, [seg(2, S, True)], [SETA, 2, FETCH])
    out = ['chip host',
           '\\ Two Ganglia Mark 2 paths from two sources that cross at node 505 (Host chip), written by',
           '\\ source_python/gen_ganglia_croise2.py (delay D = %d before A). A: 701 -> 601 S1 E4 (601 501 502 503 504 505) to 506 -> 333.' % delai,
           '\\ B: 705 -> 605 S2 (605 505 405) to 305 -> 555. Prints 111 333 555.',
           '\\ Run: python ga144_target.py COM8 COM10 examples/ganglia_croise2_.ga --both',
           '\\ "chip host" must be the first line of the file.']
    for c in GANGLIA:
        out.append('node %d' % c)
        out.append(table(c) + CODE.replace('@CALLPUMP@', '0x%X' % callpump))
    for c, d in DATA.items():
        out.append('node %d\n: dat , %s\n: main warm\n' % (c, d))
    out.append('node 701\n: fr %s\n: main east b! 111 !b %d for unext south b! 0 a! %d for @+ !b next\n'
               '    south a! @ east b! !b\n' % (' '.join(', %d' % x for x in fa), delai, len(fa) - 1))
    out.append('node 702-704\nwire west east\n')
    # hold = turns 705 waits before reading the reply of B (B holds 505 meanwhile); -1 = never read it (control)
    wait = '' if hold == 0 else ('%d for unext ' % hold if hold > 0 else '')
    if hold < 0:
        main705 = ('west a! @ south b! 0 a! %d for @+ !b next east b! !b halt' % (len(fb) - 1))
    else:
        main705 = ('west a! @ south b! 0 a! %d for @+ !b next %ssouth a! @ push\n'
                   '    east b! !b west a! @ !b pop !b' % (len(fb) - 1, wait))
    out.append('node 705\n: fr %s\n: main %s\n%s' % (' '.join(', %d' % x for x in fb), main705,
               ': halt halt\n' if hold < 0 else ''))
    out.append('node 706-707\nwire west east\n')
    out.append('node 708\n: send 0 _send8 drop _send8 _send8\n: _send8 0 _send1 7 for dup _send1 2/ next 1\n'
               ': _send1 1 and 3 or !b 960 for unext ;\n: exit 1 _send8 ;\n'
               ': main io b! west a! %d for @ send drop next exit halt\n: halt halt\n' % 2)
    sys.stdout.write('\n'.join(out))


if __name__ == '__main__':
    main()
