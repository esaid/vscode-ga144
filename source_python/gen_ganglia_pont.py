#!/usr/bin/env python3
"""Write examples/ganglia_bridge.ga: Ganglia Mark 2 (AN017) on the TARGET chip, driven from the HOST through the
transparent port bridge of AB006 (nodes 300 of both chips).

  python source_python/gen_ganglia_pont.py > examples/ganglia_bridge.ga

Host node 400 writes the frames to its south port (node 300 = bridge), Target node 400 is the first ganglion
and sees them on its south port. The replies come back the same way and Host 400 passes them to 708.
Reuses the ganglion code of gen_ganglia.py.
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gen_ganglia import CODE, table, port_call
from ga_tools import defs
from ga_tools.assembler import compile_string

GANGLIA = [400, 401, 501]
TARGETS = [402, 502]
BRIDGE = """\
node 300
: ?lo begin @b - -until ;
: dly 40 for unext !b ;
: 1bt dup dly 0x10000 or dly ;
: wpd 0x10001 !b ;
: bit -if 0x30003 1bt 2* ; then 0x30002 1bt 2* ;
: 18o 17 for bit next drop wpd ;
: 18i dup or !b 17 for begin @b -until begin @b - -until - 2 and 2/ a 2* or a! next
    a north a! ! 0x30001 1bt wpd
: idl 0x165 a! @ @b -if drop 18i ; then drop 18o begin @b -until ?lo idl ;
: main io b! wpd ?lo idl
"""


def main():
    text = 'chip x\nnode %d\n%s%s\n' % (GANGLIA[0], table(GANGLIA[0]), CODE.replace('@CALLPUMP@', '0x12000'))
    chips = compile_string(text)
    node = chips['x'].node(GANGLIA[0])
    callpump = 0x12000 | node.symbols['pump'].word_addr
    w = lambda *ops: node.asm_word(tuple(ops))
    SETA, STORE, FETCH = w('@p', 'a!', '.', '.'), w('@p', '!+', '.', '.'), w('@+', '!p', '.', '.')
    E, W, N, S = 0, 1, 2, 3
    seg = lambda n, d, last=False: (0x20000 if last else 0) | (n << 2) | d
    focus = 0x12000 | defs.node_ports(400)[2]          # south port of Target 400 (= node 300)

    def frame(path, payload):
        return [focus, callpump, 0, len(payload) - 1] + path + payload

    f1 = frame([seg(1, E, True)], [SETA, 2, FETCH])                       # 400 -> 401, delivery east to 402
    f2 = frame([seg(1, E), seg(1, N), seg(0, E, True)], [SETA, 1, FETCH])             # 401, turn north, delivery to 501? (see below)
    f3 = frame([seg(1, E, True)], [SETA, 10, STORE, 777, SETA, 10, FETCH])
    frames = [f2, f3]
    o = ['chip host',
         '\\ Ganglia Mark 2 (AN017) on the Target chip, driven by the Host through the bridge AB006, written by',
         '\\ source_python/gen_ganglia_pont.py. Host 400 sends 2 frames to its south port (node 300, bridge), Target 400',
         '\\ Target 400, 401 and 501 are ganglia, 402 and 502 hold data only. Prints 111, then the replies: 222 (read 502 after two turns),',
         '\\ 777 (write then read back on 402). Run: python ga144_target.py COM8 COM10 examples/ganglia_bridge_.ga --both',
         '\\ "chip host" must be the first line of the file.',
         BRIDGE]
    data = ': fr ' + '\n    '.join(', %d' % x for x in sum(frames, [])) + '\n'
    a2 = 0; a3 = len(f2)
    o.append('node 400\n%s: wait 500 for 262143 for unext next ;\n'
             ': rx south a! @ north b! !b south b! ;\n'
             ': main wait north b! 111 !b south b! 0 a! %d for @+ !b next rx\n'
             '    %d a! %d for @+ !b next rx halt\n: halt halt\n'
             % (data, len(f2) - 1, a3, len(f3) - 1))
    o.append('node 500\nwire south north\nnode 600\nwire south north\nnode 700\nwire south east\nnode 701-707\nwire west east\n')
    o.append('node 708\n: send 0 _send8 drop _send8 _send8\n: _send8 0 _send1 7 for dup _send1 2/ next 1\n: _send1 1 and 3 or !b 960 for unext ;\n: exit 1 _send8 ;\n: main io b! west a! 2 for @ send drop next exit halt\n: halt halt\n')
    o.append('chip target\n' + BRIDGE)
    for c in GANGLIA:
        o.append('node %d\n%s%s' % (c, table(c), CODE.replace('@CALLPUMP@', '0x%X' % callpump)))
    dat = {402: '111 , 222 , 333', 502: '111 , 222 , 444'}
    for c in TARGETS:
        o.append('node %d\n: dat , %s\n: main warm\n' % (c, dat[c]))
    sys.stdout.write('\n'.join(o))


if __name__ == '__main__':
    main()
