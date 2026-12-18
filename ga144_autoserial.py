"""Serial link of node 708 without any baud rate in the program.

To boot the chip, the ROM of node 708 measures the duration of a bit sent by the PC
and leaves it on the stack. 708serial.ga and 708recv.ga time their bits with a fixed
loop instead, right only for one speed and for a chip at its nominal speed. Send and
Terminal therefore compile the program with the words below in place of the two
standard files: they keep the measured value and wait with the loop of the ROM. The
program itself is not modified. A boot from the SPI flash measures nothing, so Flash
and Stream keep the standard files.

  source, reason = transform(ga_file)
source is the text to compile, or None with the reason why the program must be
compiled as it is.
"""
import os
import re

# delay is the wait loop of the ROM, it counts down the top of the return stack.
# The bit time is the literal at _d, main writes it there.
SERIAL = r'''
: _wait
    .. @p push ..
: _d
    , 0 delay ;
: send
    0 _send8 drop
    _send8 _send8
: _send8
    0 _send1
    7 for dup _send1 2/ next 1
: _send1
    1 and 3 or !b
    _wait drop ;
: exit 1 _send8 ;
'''

# byte is the routine of the ROM that receives 8 bits, ( d w x - d w x ): it waits
# for the start bit and leaves the levels of the pin in bits 10 to 17 of w.
RECV = r'''
: recv
    a push .. @p a! @ .. , _d pop a!
    4 . + dup dup byte drop push drop pop
    9 for 2/ unext - 0xff and ;
'''

# Replaces the start of the main of the program, and falls into it: stores the
# measured bit time, minus 4 turns for the instructions around each wait (1 to 7
# work from 115200 to 921600 baud). KEEP_A is for a program that sets a before main.
MAIN = r'''
: main
    0x3fffc . + .. @p a! ! .. , _d
: main.program
'''
KEEP_A = r'''
: main
    0x3fffc . + a push .. @p a! ! .. , _d pop a!
: main.program
'''

# Words of the standard files, without comments. A file of the user that differs
# is a custom one and is left alone.
STOCK = {
    '708serial.ga': ''': send 0 _send8 drop _send8 _send8 : _send8 0 _send1
        7 for dup _send1 2/ next 1 : _send1 1 and 3 or !b unext_baud for unext ;
        : exit 1 _send8 ;''',
    '708recv.ga': ''': recv @b begin drop @b -until drop unext_baud 2/ for unext
        0 7 for _rxbit next _rxdelay ; : _rxdelay unext_baud for unext ;
        : _rxbit unext_baud for unext 2/ @b -if drop ; then drop 0x80 or ;''',
}

TOKEN = re.compile(r'\S+')


def tokens(text):
    """The words of text outside comments, as regex matches."""
    out, pos = [], 0
    while True:
        m = TOKEN.search(text, pos)
        if not m:
            return out
        word, pos = m.group(), m.end()
        if word == '\\':
            end = text.find('\n', pos)
            pos = len(text) if end < 0 else end
        elif word == '(':
            end = text.find(')', pos)
            pos = len(text) if end < 0 else end + 1
        else:
            out.append(m)


def words(text):
    return [m.group().lower() for m in tokens(text)]


def one_line(code):
    """On a single line, so that the line numbers of the program do not move."""
    return ' '.join(m.group() for m in tokens(code))


def transform(ga_file):
    with open(ga_file, encoding='utf-8', errors='replace') as f:
        text = f.read()
    return transform_text(text, ga_file)


def transform_text(text, ga_file):
    """Same as transform, for a text (ga_file gives the folder of the include files)."""
    toks = tokens(text)
    low = [m.group().lower() for m in toks]
    if 'chip' in low:
        return None, 'program for two chips'
    # the part of the source that belongs to node 708
    start = end = None
    for i, word in enumerate(low):
        if word == 'node':
            if start is not None:
                end = i
                break
            if low[i + 1:i + 2] == ['708']:
                start = i
    if start is None:
        return None, 'no node 708'
    end = len(low) if end is None else end

    edits, serial = [], False
    for i in range(start, end - 1):
        name = low[i + 1]
        if low[i] != 'include' or name not in STOCK:
            continue
        path = os.path.join(os.path.dirname(os.path.abspath(ga_file)), name)
        if os.path.exists(path):
            with open(path, encoding='utf-8', errors='replace') as f:
                if words(f.read()) != words(STOCK[name]):
                    return None, 'custom ' + name
        code = SERIAL if name == '708serial.ga' else RECV
        serial = serial or name == '708serial.ga'
        edits.append((toks[i].start(), toks[i + 1].end(), one_line(code)))
    if not serial:
        return None, 'no 708serial.ga'
    mains = [i for i in range(start, end) if low[i] == 'main']
    defs = [i for i in mains if low[i - 1] == ':']
    if len(defs) != 1:
        return None, 'no main in node 708'
    sets_a = any(w in ('/a', 'boot') for w in low[start:end])
    for i in mains:
        if i == defs[0]:
            edits.append((toks[i - 1].start(), toks[i].end(), one_line(KEEP_A if sets_a else MAIN)))
        else:
            edits.append((toks[i].start(), toks[i].end(), 'main.program'))

    for a, b, new in sorted(edits, reverse=True):
        # keep the newlines of what is replaced
        text = text[:a] + new + '\n' * text[a:b].count('\n') + text[b:]
    return text, None
