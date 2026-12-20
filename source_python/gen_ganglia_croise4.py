#!/usr/bin/env python3
"""Write examples/ganglia_croise4.ga: THREE Ganglia paths that meet at one node X = 503 (Host chip).

  python source_python/gen_ganglia_croise4.py [--attente W] [--seul ACB] [--decale D] [--depart W] > examples/ganglia_croise4.ga

X has 4 links, so at most two paths can use it with disjoint links; here three frames ARRIVE at X by three different
ports (west, north, east) and all leave by the south port to the data node 403, which they read at RAM[1], [2], [3]:
  A: source 701 -> 601, S1 E2 then a zero-length S segment: ganglia 601 501 502 503, arrives at X from the WEST   -> 111
  C: source 703 -> 603, S1 then S0:                         ganglia 603 503,         arrives at X from the NORTH  -> 333
  B: source 704 -> 604, S1 W1 then S0:                      ganglia 604 504 503,     arrives at X from the EAST   -> 222
The sources 701, 703, 704 are on the print chain and push the replies east in the order A C B: the Host prints 111 333 222.

--depart W (default 500): every source waits W x 262143 turns (0.3 s per 500) before sending. Without it a source that
  already runs disturbs the loading of the nodes behind it (704) and the program silently never answers.
--attente W (default 0): X waits W x 262143 turns BEFORE its `warm`, so the frames that arrive meanwhile are all blocked
  writing their first word to X: X then sees several writers waiting at once. RESULT (EVB002): any such pair or trio
  corrupts (A+B prints 222 222) or deadlocks (A+C, C+B, A+C+B); a single frame is fine. This is the multiport read hazard
  of multiport.ga (`warm` = ROM `await` reads all the ports of the node in one read).
--seul ACB: keep only the listed frames.  --decale D: C starts D turns after A and B 2 D turns after A.
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gen_ganglia import CODE, table
from ga_tools import defs
from ga_tools.assembler import compile_string

GANGLIA = [601, 501, 502, 503, 603, 604, 504]


def main():
    wait = int(sys.argv[sys.argv.index('--attente') + 1]) if '--attente' in sys.argv else 0
    text = 'chip x\nnode 601\n%s%s\n' % (table(601), CODE.replace('@CALLPUMP@', '0x12000'))
    node = compile_string(text)['x'].node(601)
    callpump = 0x12000 | node.symbols['pump'].word_addr
    w = lambda *ops: node.asm_word(tuple(ops))
    SETA, FETCH = w('@p', 'a!', '.', '.'), w('@+', '!p', '.', '.')
    E, W, N, S = 0, 1, 2, 3
    seg = lambda n, d, last=False: (0x20000 if last else 0) | (n << 2) | d

    def frame(src, path, idx):
        pl = [SETA, idx, FETCH]
        return [0x12000 | defs.node_ports(src)[2], callpump, 0, len(pl) - 1] + path + pl

    fa = frame(701, [seg(1, S), seg(2, E), seg(0, S, True)], 1)
    fc = frame(703, [seg(1, S), seg(0, S, True)], 3)
    fb = frame(704, [seg(1, S), seg(1, W), seg(0, S, True)], 2)
    out = ['chip host',
           '\\ Three Ganglia paths arriving together at node 503 by the west (A), north (C) and east (B) ports, written by',
           '\\ source_python/gen_ganglia_croise4.py (X waits %d x 262143 turns before warm). With 0 it prints 111 333 222 (A C B); with a wait the frames' % wait,
           '\\ blocked together at X corrupt (A and B: 222 222) or deadlock (see the generator).',
           '\\ Run: python ga144_target.py COM8 COM10 examples/ganglia_croise4_.ga --both',
           '\\ "chip host" must be the first line of the file.']
    for c in GANGLIA:
        code = CODE.replace('@CALLPUMP@', '0x%X' % callpump)
        if c == 503 and wait > 0:
            code = code.replace(': main warm', ': wait %d for 262143 for unext next ;\n: main wait warm' % wait)
        out.append('node %d' % c)
        out.append(table(c) + code)
    out.append('node 403\n: dat , 100 , 111 , 222 , 333\n: main warm\n')
    fr = lambda f: ': fr ' + ' '.join(', %d' % x for x in f)
    dec = int(sys.argv[sys.argv.index('--decale') + 1]) if '--decale' in sys.argv else 0
    depart = int(sys.argv[sys.argv.index('--depart') + 1]) if '--depart' in sys.argv else 500
    delay = {'A': 0, 'C': dec, 'B': 2 * dec}
    act = sys.argv[sys.argv.index('--seul') + 1] if '--seul' in sys.argv else 'ACB'
    src = {'A': (701, fa), 'C': (703, fc), 'B': (704, fb)}
    done = 0
    for key in 'ACB':
        node_no, f = src[key]
        if key not in act:
            out.append('node %d\nwire west east\n' % node_no)
        else:
            fwd = '' if done == 0 else ('west a! %s' % ' '.join(['@ east b! !b'] * done))
            dl = ('%d for 262143 for unext next ' % depart if depart else '') + (('%d for unext ' % delay[key]) if delay[key] else '')
            main = ('%ssouth b! 0 a! %d for @+ !b next south a! @ push\n    %s pop east b! !b'
                    % (dl, len(f) - 1, fwd))
            out.append('node %d\n%s\n: main %s\n' % (node_no, fr(f), main))
            done += 1
        if key == 'A':
            out.append('node 702\nwire west east\n')
    out.append('node 705-707\nwire west east\n')
    out.append('node 708\n: send 0 _send8 drop _send8 _send8\n: _send8 0 _send1 7 for dup _send1 2/ next 1\n'
               ': _send1 1 and 3 or !b 960 for unext ;\n: exit 1 _send8 ;\n'
               ': main io b! west a! %d for @ send drop next exit halt\n: halt halt\n' % (len(act) - 1))
    sys.stdout.write('\n'.join(out))


if __name__ == '__main__':
    main()
