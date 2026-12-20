#!/usr/bin/env python3
"""Write examples/ganglia_croise3.ga: two Ganglia paths that cross on the TARGET chip, one of them coming through the bridge.

  python source_python/gen_ganglia_croise3.py [--hold H] > examples/ganglia_croise3.ga

Two chips (EVB002), run with: python ga144_target.py COM8 COM10 examples/ganglia_croise3_.ga --both
  A (source = Host 400, through the AB006 bridge, enters Target 400 from the south = node 300):
      E1 N1 then a zero-length segment E: ganglia 400 401 501, delivery to 502 (RAM[1] -> 222). Printed by the Host 708 (COM8).
  B (source = Target node 402, enters ganglion 401 from the EAST):
      a single ganglion 401, delivery south to 301 (RAM[2] -> 888). Printed by the Target 708 (COM10) through wire nodes
      403..407, 408, 508, 608.
Node 401 is crossed by A (west -> north) and by B (east -> south): two different ports, a real crossing.
H = number of 0.3 ms-ish waits of `1 for unext` ... see below: node 402 sends B right after its boot, then waits H * 0.2 ms
(`H for 262143 for unext next`, about 0.3 s per 500) BEFORE reading the reply, so B holds 401 while the Host sends A
(Host 400 waits about 0.3 s after its boot). H = 0: reads at once. H < 0: never reads the reply (control: A must stay stuck).
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gen_ganglia import CODE, table
from ga_tools import defs
from ga_tools.assembler import compile_string

GANGLIA = [400, 401, 501]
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
    hold = int(sys.argv[sys.argv.index('--hold') + 1]) if '--hold' in sys.argv else 0
    text = 'chip x\nnode %d\n%s%s\n' % (GANGLIA[0], table(GANGLIA[0]), CODE.replace('@CALLPUMP@', '0x12000'))
    node = compile_string(text)['x'].node(GANGLIA[0])
    callpump = 0x12000 | node.symbols['pump'].word_addr
    w = lambda *ops: node.asm_word(tuple(ops))
    SETA, FETCH = w('@p', 'a!', '.', '.'), w('@+', '!p', '.', '.')
    E, W, N, S = 0, 1, 2, 3
    seg = lambda n, d, last=False: (0x20000 if last else 0) | (n << 2) | d

    def frame(focus_port, path, payload):
        return [0x12000 | focus_port, callpump, 0, len(payload) - 1] + path + payload

    fa = frame(defs.node_ports(400)[2], [seg(1, E), seg(1, N), seg(0, E, True)], [SETA, 1, FETCH])
    fb = frame(defs.node_ports(402)[3], [seg(0, S, True)], [SETA, 2, FETCH])
    out = ['chip host',
           '\\ Two Ganglia paths that cross at Target node 401 (A through the bridge from the Host, B from Target node 402),',
           '\\ written by source_python/gen_ganglia_croise3.py (hold %d). Host prints 111 222 (COM8), Target prints 888 (COM10).' % hold,
           '\\ Run: python ga144_target.py COM8 COM10 examples/ganglia_croise3_.ga --both',
           '\\ "chip host" must be the first line of the file.',
           BRIDGE]
    data = ': fr ' + '\n    '.join(', %d' % x for x in fa) + '\n'
    out.append('node 400\n%s: wait 500 for 262143 for unext next ;\n'
               ': rx south a! @ north b! !b south b! ;\n'
               ': main wait north b! 111 !b south b! 0 a! %d for @+ !b next rx halt\n: halt halt\n' % (data, len(fa) - 1))
    out.append('node 500\nwire south north\nnode 600\nwire south north\nnode 700\nwire south east\nnode 701-707\nwire west east\n')
    out.append('node 708\n: send 0 _send8 drop _send8 _send8\n: _send8 0 _send1 7 for dup _send1 2/ next 1\n'
               ': _send1 1 and 3 or !b 960 for unext ;\n: exit 1 _send8 ;\n'
               ': main io b! west a! 1 for @ send drop next exit halt\n: halt halt\n')
    out.append('chip target\n' + BRIDGE)
    for c in GANGLIA:
        out.append('node %d\n%s%s' % (c, table(c), CODE.replace('@CALLPUMP@', '0x%X' % callpump)))
    out.append('node 502\n: dat , 111 , 222 , 444\n: main warm\n')
    out.append('node 301\n: dat , 111 , 222 , 888\n: main warm\n')
    # source of B
    h = ('%d for 262143 for unext next ' % hold) if hold > 0 else ''
    if hold < 0:
        tail = 'halt'
    else:
        tail = '%swest a! @ east b! !b' % h
    out.append('node 402\n%s: main west b! 0 a! %d for @+ !b next %s\n: halt halt\n'
               % (': fr ' + '\n    '.join(', %d' % x for x in fb) + '\n', len(fb) - 1, tail))
    out.append('node 403-407\nwire west east\nnode 408\nwire west north\nnode 508\nwire south north\nnode 608\nwire south north\n')
    out.append('node 708\n: send 0 _send8 drop _send8 _send8\n: _send8 0 _send1 7 for dup _send1 2/ next 1\n'
               ': _send1 1 and 3 or !b 904 for unext ;\n: exit 1 _send8 ;\n'
               ': main io b! south a! @ send drop exit halt\n: halt halt\n')
    sys.stdout.write('\n'.join(out))


if __name__ == '__main__':
    main()
