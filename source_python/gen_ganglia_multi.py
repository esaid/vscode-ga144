#!/usr/bin/env python3
"""Write examples/ganglia_multi.ga: Ganglia Mark 2 (AN017), a reply of K words (Host chip).

  python source_python/gen_ganglia_multi.py [--k K] > examples/ganglia_multi.ga

Node 701 sends ONE frame: path E1, S1 (601 602 502), delivery to node 402, reply count K - 1. The payload is
only 5 words, `@p a!` 2 | `@p push` K-1 | `@+ !p unext` : the delivery node loops on ONE instruction word
(unext re-executes the word already in I, nothing more is fetched from the port), so it returns K words of its
RAM starting at RAM[2]. Several `@+ !p` words in a row would deadlock: the first replies come back while the
source is still writing the last payload words and the chain only buffers a few words. Here the whole frame has
left 701 before the first reply, and 701 then reads K words and forwards them to 708 (prints 111 then K words).
Node 402 holds 40 words: RAM[2+i] = 100 + i.
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gen_ganglia import CODE, table
from ga_tools import defs
from ga_tools.assembler import compile_string

GANGLIA = [601, 602, 502]
SOURCE = 701


def main():
    k = int(sys.argv[sys.argv.index('--k') + 1]) if '--k' in sys.argv else 8
    text = 'chip x\nnode %d\n%s%s\n' % (GANGLIA[0], table(GANGLIA[0]), CODE.replace('@CALLPUMP@', '0x12000'))
    node = compile_string(text)['x'].node(GANGLIA[0])
    callpump = 0x12000 | node.symbols['pump'].word_addr
    w = lambda *ops: node.asm_word(tuple(ops))
    SETA, PUSH, LOOP = w('@p', 'a!', '.', '.'), w('@p', 'push', '.', '.'), w('@+', '!p', 'unext', '.')
    seg = lambda n, d, last=False: (0x20000 if last else 0) | (n << 2) | d
    payload = [SETA, 2, PUSH, k - 1, LOOP]
    fr = [0x12000 | defs.node_ports(SOURCE)[2], callpump, k - 1, len(payload) - 1,
          seg(1, 0), seg(1, 3, True)] + payload
    out = ['chip host',
           '\\ Ganglia Mark 2: a reply of %d words, written by source_python/gen_ganglia_multi.py. 701 sends one frame' % k,
           '\\ (E1 S1, ganglia 601 602 502, delivery to 402) whose payload loops on `@+ !p unext`; prints 111 then RAM[2..%d] of 402 = 100..%d.' % (k + 1, 99 + k),
           '\\ Run: python ga144_target.py COM8 COM10 examples/ganglia_multi_.ga --both',
           '\\ "chip host" must be the first line of the file.']
    for c in GANGLIA:
        out.append('node %d' % c)
        out.append(table(c) + CODE.replace('@CALLPUMP@', '0x%X' % callpump))
    out.append('node 402\n: dat , 0 , 1 %s\n: main warm\n' % ' '.join(', %d' % (100 + i) for i in range(40)))
    out.append('node 701\n: fr %s\n: main east b! 111 !b south b! 0 a! %d for @+ !b next\n'
               '    south a! east b! %d for @ !b next\n' % (' '.join(', %d' % x for x in fr), len(fr) - 1, k - 1))
    out.append('node 702-707\nwire west east\n')
    out.append('node 708\n: send 0 _send8 drop _send8 _send8\n: _send8 0 _send1 7 for dup _send1 2/ next 1\n'
               ': _send1 1 and 3 or !b 960 for unext ;\n: exit 1 _send8 ;\n'
               ': main io b! west a! %d for @ send drop next exit halt\n: halt halt\n' % k)
    sys.stdout.write('\n'.join(out))


if __name__ == '__main__':
    main()
