#!/usr/bin/env python3
"""Write examples/ganglia_croise.ga: two Ganglia Mark 2 (AN017) paths that CROSS at node 502 (Host chip).

  python source_python/gen_ganglia_croise.py [--enchaine] [--inverse] > examples/ganglia_croise.ga

Both frames enter at 601 from node 701 (south port of 701).
  A: E1, S2  -> ganglia 601 602 502 402, delivery to 302 (reads RAM[2] -> 333)   502 is crossed going south
  B: S1, E2  -> ganglia 601 501 502 503, delivery to 504 (reads RAM[2] -> 555)   502 is crossed going east
By default 701 sends A, reads its reply, then sends B and reads its reply (the paths cross at different
times). --enchaine: A then B back to back: DEADLOCKS (ganglion 601 waits for the reply of A inside `payload`,
701 is blocked writing B, nobody reads the reply): one source can have only one frame in flight, see
gen_ganglia_croise2.py for two simultaneous frames. --inverse: B first, then A. The nodes 302 and 504 have no code but `warm` and a table of values.
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gen_ganglia import CODE, table
from ga_tools import defs
from ga_tools.assembler import compile_string

GANGLIA = [601, 602, 502, 402, 501, 503]
DATA = {302: '111 , 222 , 333', 504: '111 , 444 , 555'}
SOURCE = 701


def main():
    seq = '--enchaine' not in sys.argv
    inv = '--inverse' in sys.argv
    text = 'chip x\nnode %d\n%s%s\n' % (GANGLIA[0], table(GANGLIA[0]), CODE.replace('@CALLPUMP@', '0x12000'))
    node = compile_string(text)['x'].node(GANGLIA[0])
    callpump = 0x12000 | node.symbols['pump'].word_addr
    w = lambda *ops: node.asm_word(tuple(ops))
    SETA, FETCH = w('@p', 'a!', '.', '.'), w('@+', '!p', '.', '.')
    E, W, N, S = 0, 1, 2, 3
    seg = lambda n, d, last=False: (0x20000 if last else 0) | (n << 2) | d
    focus = 0x12000 | defs.node_ports(SOURCE)[2]          # south port of 701

    def frame(path, payload):
        return [focus, callpump, 0, len(payload) - 1] + path + payload

    fa = frame([seg(1, E), seg(2, S, True)], [SETA, 2, FETCH])
    fb = frame([seg(1, S), seg(2, E, True)], [SETA, 2, FETCH])
    frames = [fb, fa] if inv else [fa, fb]
    la, lb = len(frames[0]), len(frames[1])
    out = ['chip host',
           '\\ Two Ganglia Mark 2 paths that cross at node 502 (Host chip), written by source_python/gen_ganglia_croise.py.',
           '\\ A: E1 S2 (601 602 502 402) delivery to 302 -> 333.  B: S1 E2 (601 501 502 503) delivery to 504 -> 555.',
           '\\ Run: python ga144_target.py COM8 COM10 examples/ganglia_croise_.ga --both',
           '\\ "chip host" must be the first line of the file.']
    for c in GANGLIA:
        out.append('node %d' % c)
        out.append(table(c) + CODE.replace('@CALLPUMP@', '0x%X' % callpump))
    for c, d in DATA.items():
        out.append('node %d\n: dat , %s\n: main warm\n' % (c, d))
    data = ': fr ' + '\n    '.join(', %d' % x for x in sum(frames, [])) + '\n'
    if seq:
        body = ('0 a! %d for @+ !b next rx\n    %d a! %d for @+ !b next rx\n' % (la - 1, la, lb - 1))
    else:
        body = ('0 a! %d for @+ !b next\n    %d a! %d for @+ !b next rx rx\n' % (la - 1, la, lb - 1))
    out.append('node %d\n%s: rx south a! @ east b! !b south b! ;\n'
               ': main east b! 111 !b south b! %s' % (SOURCE, data, body))
    out.append('node 702-707\nwire west east\n')
    out.append('node 708\n: send 0 _send8 drop _send8 _send8\n: _send8 0 _send1 7 for dup _send1 2/ next 1\n'
               ': _send1 1 and 3 or !b 960 for unext ;\n: exit 1 _send8 ;\n'
               ': main io b! west a! 2 for @ send drop next exit halt\n: halt halt\n')
    sys.stdout.write('\n'.join(out))


if __name__ == '__main__':
    main()
