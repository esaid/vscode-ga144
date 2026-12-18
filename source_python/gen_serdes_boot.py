#!/usr/bin/env python3
"""Make the boot frame of node 001 of the Target (sent through the SERDES by node 701 of the Host).

  python gen_serdes_boot.py examples/target_big_prog.ga examples/target_big_host.ga examples/target_big.ga

The first file defines `chip target` / `node 1`; it is assembled by ga_tools. The second is the
Host source with the markers @FRAME@ (replaced by the definition `: frame , w ...` for node 601,
which only holds the words, its code is `warm`: node 701 reads them by port execution, AB004),
@SETA@ and @FETCH@ (instruction words executed by node 601) and @NW@ (words to send, minus 2).
The frame: loader `@p push` N-1, `@p a!` 0, `@p !+ unext` (each word leaves the stack as it
found it: the SERDES needs T = 0x3FFFE at every fetch), the N words of the program, then a jump
to its start. Words are in the form they have in RAM (xor 0x15555 applied).
"""
import os
import sys


def main():
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    target_src, host_tpl, out = sys.argv[1:]
    import ga_tools
    ga_tools.clear_chips()
    ga_tools.optimize_0(True)
    ga_tools.optimize_plus(True)
    here = os.getcwd()
    os.chdir(os.path.dirname(os.path.abspath(target_src)))
    try:
        ga_tools.include_file(os.path.basename(target_src))
        ga_tools.do_compile()
    finally:
        os.chdir(here)
    chips = ga_tools.get_chips()
    node = chips['target'].node(1)
    code = node.assemble(check_size=True)
    w = node.asm_words
    frame = (w([('@p', 'push', '.', '.')]) + [len(code) - 1]
             + w([('@p', 'a!', '.', '.')]) + [0]
             + w([('@p', '!+', 'unext', '.')])
             + list(code) + [node.asm_word(('jump', node.start_addr()))])
    text = open(host_tpl, encoding='utf-8').read()
    data = ': frame ' + '\n    '.join(', %d' % x for x in frame) + '\n: main warm\n'
    seta = node.asm_word(('@p', 'a!', '.', '.'))
    fetch = node.asm_word(('@+', '!p', '.', '.'))
    for key, value in (('@FRAME@', data), ('@SETA@', '0x%X' % seta),
                       ('@FETCH@', '0x%X' % fetch), ('@NW@', str(len(frame) - 2))):
        if key not in text:
            sys.exit('marker %s missing in %s' % (key, host_tpl))
        text = text.replace(key, value)
    open(out, 'w', encoding='utf-8').write(text)
    print('%d words of program, frame of %d words, written to %s' % (len(code), len(frame), out))


if __name__ == '__main__':
    main()
