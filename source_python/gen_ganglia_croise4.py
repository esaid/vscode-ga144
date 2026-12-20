#!/usr/bin/env python3
"""Write examples/ganglia_croise4.ga: THREE Ganglia paths that meet at one node X = 503 (Host chip).

  python source_python/gen_ganglia_croise4.py [--attente W] [--seul ACB] [--decale D] [--depart W] [--poll] > examples/ganglia_croise4.ga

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
--poll: node X does NOT use the ROM `warm` but its own idle loop: it reads `io`, looks at which neighbour is writing
  (bits 15/13/11/9 = right/down/left/up = ports 0x1D5/0x115/0x175/0x145) and jumps into that ONE port (`push ;` with the port
  address in T: P becomes the port, the frame executes from it exactly as after a `call` from warm), then starts again. `pump` also drops the return address of the focus call (with warm it points back to the multiport
  idle, with a single port it would leave X listening to that one port only).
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
    poll = '--poll' in sys.argv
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
           *(('\\ source_python/gen_ganglia_croise4.py --poll: node 503 has its own idle loop (polls io, reads ONE port) instead of the ROM warm,',
            '\\ and is held %d x 262143 turns by node 403 so that the 3 frames wait together: all pass, prints 111 333 222.' % wait) if poll else
           ('\\ source_python/gen_ganglia_croise4.py (X waits %d x 262143 turns before warm). With 0 it prints 111 333 222 (A C B); with a wait the frames' % wait,
            '\\ blocked together at X corrupt (A and B: 222 222) or deadlock (see the generator).')),
           '\\ Run: python ga144_target.py COM8 COM10 examples/ganglia_croise4_.ga --both',
           '\\ "chip host" must be the first line of the file.']
    for c in GANGLIA:
        code = CODE.replace('@CALLPUMP@', '0x%X' % callpump)
        if c == 503:
            pre = (': wait %d for 262143 for unext next ;\n' % wait) if wait > 0 and not poll else ''
            call = ('south a! @ drop ' if poll else 'wait ') if wait > 0 else ''   # poll: 403 releases X (X has no room for a delay loop)
            if poll:
                mask = {0x145: 0x200, 0x175: 0x800, 0x115: 0x2000, 0x1D5: 0x8000}
                north, east, south, west = defs.node_ports(503)
                body = (': go push ;\n'
                        ': try push over and if drop drop pop go idle ; then drop pop drop ;\n'
                        ': idle io b! @b')
                for pa in (west, north, east):
                    body += ' 0x%X 0x%X try' % (mask[pa], pa)
                body += ' drop idle ;\n'
                code = code.replace(': pump pop a!', ': pump pop a! pop drop')   # drop the return address of the focus call: the end `;` then returns into idle
                code = code.replace(': main warm', pre + body + ': main %sidle' % call)
            elif wait > 0:
                code = code.replace(': main warm', pre + ': main wait warm')
        out.append('node %d' % c)
        out.append(table(c) + code)
    rel = (': main %d for 262143 for unext next north b! 0 !b warm\n' % wait) if (poll and wait > 0) else ': main warm\n'
    out.append('node 403\n: dat , 100 , 111 , 222 , 333\n' + rel)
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
