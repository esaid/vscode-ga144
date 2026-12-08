"""Write examples/spectre.ga (8 band spectrum analyzer) and simulate it.

  python source_python/gen_spectre.py .       (from the repository folder)

Change BANDS or Q below, run, then pre-compile examples/spectre.ga.
If BANDS or GAINS change, also change them in ga144_spectre.py.
"""
import math
import sys

FS, Q, BLOCK = 15510, 2.0, 1024
BANDS = (125, 220, 380, 650, 1100, 1900, 3200, 5500)
# internal gain of the low bands, against the rounding noise of *.17 (the PC
# divides by it). A larger gain overflows on a loud low sound.
GAINS = (8, 4, 2, 1, 1, 1, 1, 1)
# largest | x - x2 | given to a first section with a gain: the filter can then
# never overflow (an overflow starts an oscillation which does not stop)
CLIPS = (1000, 3500, 12000, 0, 0, 0, 0, 0)
# node of the first section, node of the second one, input port, output port
PLACES = [(116, 115, 'east', 'west', 'east', 'west'),
          (114, 113, 'east', 'west', 'east', 'west'),
          (112, 111, 'east', 'west', 'east', 'west'),
          (110, 109, 'east', 'west', 'east', 'west'),
          (208, 209, 'south', 'east', 'west', 'east'),
          (210, 211, 'west', 'east', 'west', 'east'),
          (212, 213, 'west', 'east', 'west', 'east'),
          (214, 215, 'west', 'east', 'west', 'east')]


def coefficients(f):
    w = 2 * math.pi * f / FS
    alpha = math.sin(w) / (2 * Q)
    return [int(round(v / (1 + alpha) * 131072)) for v in
            (alpha, math.cos(w), -(1 - alpha))]


STEP = """: mul *.17 push drop pop ;
: step ( x - y )
    0 a! @+ @ over ! push drop pop
    over 0 a! ! - . + 1 . + %d mul
    2 a! @+ @ over ! %d mul
    push %d mul 2* pop . + . + 2 . +
    dup 2 a! ! ;
"""


def program():
    out = r"""
\  8 band spectrum analyzer for the INMP441 microphone (wiring: i2snodes.ga)
\  PC side: the Terminal button thanks to the next line, or
\      python ga144_spectre.py COMx examples/spectre_.ga
\ terminal: spectre
\  Bands: 125 220 380 650 1100 1900 3200 5500 Hz.
\  Each band is two identical band pass sections, one per node ( Q = 2, at
\  15510 samples per second ), with the ROM multiply *.17:
\      y = b0 ( x - x2 ) + 2 c1 y1 + c2 y2        RAM 0..3 = x1 x2 y1 y2
\  The second node keeps the largest | output | of the block (RAM 4).
\  The 2 added to y compensates the truncation of *.17.
\  The b0 of the first section of the bands 125, 220 and 380 Hz is multiplied
\  by 8, 4 and 2 against the rounding noise, the PC divides the level. Their
\  x - x2 is limited ( clip ), else a loud sound starts an overflow oscillation.
\  Constants of a node, in order b0 c2 c1, all times 131072:
\      w = 2 pi f / 15510    a = sin w / 4    b0 = a / ( 1 + a )
\      c1 = cos w / ( 1 + a )      c2 = - ( 1 - a ) / ( 1 + a )
\  File written by source_python/gen_spectre.py
\  Every node passes the samples on. After 1024 samples each pair adds its level
\  (peak) behind the levels of the previous bands.
\  Output: 87381 (marker), then 8 levels, about 15 times per second.
\  Samples: 317 -> 217 (halved) -> 117 -> 116 ... 109 -> 108 -> 208 ... 215
\  Levels:  215 -> 216 -> 316 -> 315 ... 308 -> 408 -> 508 -> 608 -> 708

include i2snodes.ga

node 708
include 708serial.ga
: main io b! south a!
: loop @ send drop loop ;

node 217
/a north  /b south
: main @ 2/ !b main ;

node 117
wire north west
node 108
wire east north

node 216
/a west  /b north
: main 1023 for @ drop next 0x15555 !b 7 for @ !b next main ;

node 316
wire south west
node 309-315
wire east west
node 308
wire east north
node 408-608
wire south north
"""
    for k, (f, place) in enumerate(zip(BANDS, PLACES)):
        first, second, in1, out1, in2, out2 = place
        b0, c1, c2 = coefficients(f)
        step = STEP % (b0 * GAINS[k], c2, c1)  # first section: with the gain
        relay = '    %s a! %d for @ !b unext\n' % (in1, k - 1) if k else ''
        out += '\n\\ %d Hz\nnode %d\n, 0 , 0 , 0 , 0\n/b %s\n' % (f, first, out1)
        if CLIPS[k]:
            low = (': lim ( v - v ) dup %d . + -if drop ; then drop drop %d ;\n'
                   ': clip ( d - d ) -if - lim - ; then lim ;\n') % (-CLIPS[k], CLIPS[k])
            step = low + step.replace('1 . + %d mul' % (b0 * GAINS[k]),
                                      '1 . + clip %d mul' % (b0 * GAINS[k]))
        out += step
        out += ': main\n    1023 for %s a! @ dup !b step !b next\n%s    main ;\n' % (in1, relay)
        relay = '    %s a! %d for @ !b unext\n' % (in2, k - 1) if k else ''
        out += '\nnode %d\n, 0 , 0 , 0 , 0 , 0\n/b %s\n' % (second, out2)
        step = STEP % (b0, c2, c1)
        out += step
        out += ': max - over . + - -if drop ; then + ;\n'
        out += ': keep ( y - ) -if - 1 . + then 4 a! @ max ! ;\n'
        out += (': main\n    1023 for %s a! @ !b %s a! @ step keep next\n%s'
                '    4 a! @ !b 0 4 a! !\n    main ;\n') % (in2, in2, relay)
    return out


def level(samples, f, clips=True):
    """Same integer computation as the two nodes, peak of one block."""
    b0, c1, c2 = coefficients(f)
    first = b0 * GAINS[BANDS.index(f)]
    limit = CLIPS[BANDS.index(f)] if clips else 0

    def wrap(v):
        v &= 0x3FFFF
        return v - 0x40000 if v & 0x20000 else v
    state = [[0, 0, 0, 0], [0, 0, 0, 0]]
    peak = 0
    result = []
    for n, x in enumerate(samples):
        for k, top, s in zip((first, b0), (limit, 0), state):
            x1, x2, y1, y2 = s
            d = wrap(x - x2)
            if top:  # like the word clip
                d = ~min(~d, top) if d < 0 else min(d, top)
            y = (d * k) >> 17
            y += 2 * ((y1 * c1) >> 17) + ((y2 * c2) >> 17) + 2  # 2: mean truncation of *.17
            y = wrap(y)
            s[:] = [x, x1, y, y1]
            x = y
        peak = max(peak, abs(x))
        if n % BLOCK == BLOCK - 1:
            result.append(peak)
            peak = 0
    return result


if __name__ == '__main__':
    repo = sys.argv[1]
    open(repo + '/examples/spectre.ga', 'w', encoding='utf-8', newline='\n').write(program())
    print('niveau (crete) pour une sinusoide d\'amplitude 8000, par bande :')
    print('tone   ' + ' '.join('%6d' % f for f in BANDS) + '   <- bande')
    import random
    random.seed(1)
    print('bruit faible (+-20) : ' + str([max(level([random.randint(-20, 20) for n in range(8 * BLOCK)], f)[2:]) // k
                                  for f, k in zip(BANDS, GAINS)]))
    for tone in (0,) + BANDS + (500, 1450):
        sig = [int(8000 * math.sin(2 * math.pi * tone * n / FS)) + random.randint(-20, 20) for n in range(8 * BLOCK)]
        print('%5d  ' % tone + ' '.join('%6d' % (level(sig, f)[-1] // k) for f, k in zip(BANDS, GAINS)))
