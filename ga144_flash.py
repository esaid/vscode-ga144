#!/usr/bin/env python3
"""Write a GA144 program into the SPI flash (node 705) so that it starts at reset.

  python ga144_flash.py COM12 id
  python ga144_flash.py stream examples/blink500_.ga [out.bin]   (no port)
  python ga144_flash.py COM12 write examples/blink500_stream_.bin
  python ga144_flash.py COM12 write examples/blink500_.ga        (both steps)
  python ga144_flash.py COM12 dump [nbytes]
  python ga144_flash.py COM12 erase [nbytes]
  python ga144_flash.py COM12 save file.bin [nbytes]   (default 64 KB)
  python ga144_flash.py COM12 restore file.bin
  python ga144_flash.py COM12 reset

  options: --ga-tools DIR   folder that contains the ga_tools package
           --listen N       after write/reset, print for N seconds the words
                            sent by node 708 (708serial.ga send)
           --delay MS       write: node 705 waits MS ms before loading the nodes
           --short          write (test): load only nodes 605..600 and 500
           --speed N        speed of the link the program is compiled for (default 460800),
                            and highest speed of the flash bridge (default 921600)
           --timing P       % added to the bits sent by the program (chip faster than nominal,
                            about +5 for an EVB002). A program started from the flash keeps a
                            fixed bit time: Send and Terminal measure it, the flash cannot

write: pre-compile first (gaparser2 foo.ga gives foo_.ga). The program is
compiled by ga_tools into a bootstream for node 705 (SPI boot) instead of
node 708 (serial boot), erased and written at address 0 of the flash, read
back and compared, then the chip is reset to start it from the flash.

The flash is accessed through examples/flashwriter.ga (run on the chip by
serial boot, see that file for the protocol). Do not keep another program
(ga --port, terminal) open on the port: only one program can hold it, and
closing it resets the chip.
"""
import os
import sys
import time

BAUD = 460800
# Speeds of the flash bridge, fastest first (its bit time is measured by the chip,
# see auto_writer). Not every board accepts the fastest ones: --speed, the speed
# found by "Test GA144", is then the highest one tried.
BRIDGE_BAUDS = (921600, 460800, 230400, 115200)
BLOCK = 65536          # large erase unit (D8h), same on the known chips
PLAIN = 512            # words: above this flashwriter.ga answers a checksum only
CHUNK = 65536          # bytes verified by one checksum
HERE = os.path.dirname(os.path.abspath(__file__))
WRITER = os.path.join(HERE, 'examples', 'flashwriter.ga')
SECTOR = 4096          # erase unit (20h), same on the known chips
PAGE = 256             # page program unit (02h), same on the known chips
FLASH_SIZE = 1 << 20   # smallest known flash: a boot stream must fit in it
# JEDEC id without the manufacturer byte (see Bridge.jedec) -> name, size
FLASH_CHIPS = {
    0x1614: ('SST25WF080B', 1 << 20),              # kit version 1
    0x6018: ('Winbond W25Q128FW', 16 << 20),       # kit version 2, not tested
    0x7018: ('ISSI IS25WP128', 16 << 20),          # kit2
}
SPI_EXEC = 0xB6        # ROM address of spi-exec in node 705
TRAILER = 16           # zero bytes after the boot stream, see pack18
SPI_DELAY = 5          # half bit delay after the speedup frame (as eForth)
DESELECT = 0x2F        # io of node 705: chip select high, clock high, data low
# words copied from the polyForth image written by arrayForth
SPEEDUP = (0x04DB2, SPI_DELAY, 0x114B6)    # @p dup . . / 5 / jump spi-exec
PUMP = (0x04DAF, 0x2FAB2, 0x05A72)         # @p dup a! @p / push ! / @p ! unext
IDLE = [0x04BB2, 0x0015D, 0x100A9]         # @p b! / io / jump warm
CALL_WARM = 0x134A9    # what ga_tools puts in the RAM of an unused node
FRAME_BIAS = 0x10000   # word0 = address + 0x10000 (as in the factory flash and arrayForth head)

try:
    import serial  # pyserial
except ImportError:
    sys.exit('pyserial missing: python -m pip install pyserial')


# A program started from the flash has no PC to measure its bit time: it keeps the fixed one
# (unext_baud). --speed N sets the speed it is compiled for and --timing P (%) lengthens its
# bits for a chip faster than nominal (the EVB002 is about 5 % fast), as Send does.
LINK = {'--speed': BAUD, '--timing': 0}
SPEED_GIVEN = []    # not empty when --speed is on the command line


def bridge_bauds():
    if not SPEED_GIVEN:
        return BRIDGE_BAUDS
    top = LINK['--speed']
    return (top,) + tuple(b for b in BRIDGE_BAUDS if b < top)


def program_baud():
    return LINK['--speed'] / (1 + LINK['--timing'] / 100)


def take_link_options(args):
    if '--speed' in args:
        SPEED_GIVEN.append(True)
    for option in LINK:
        if option in args:
            i = args.index(option)
            try:
                LINK[option] = int(args[i + 1])
            except (IndexError, ValueError):
                sys.exit(option + ' needs a number, for example --speed 460800 --timing 5')
            del args[i:i + 2]
    if LINK['--speed'] <= 0 or not -50 < LINK['--timing'] < 50:
        sys.exit('--speed or --timing out of range')


def load_ga_tools(args):
    if '--ga-tools' in args:
        i = args.index('--ga-tools')
        sys.path.insert(0, args[i + 1])
        del args[i:i + 2]
    try:
        import ga_tools
    except ImportError:
        sys.exit('ga_tools missing: python -m pip install '
                 'https://github.com/mschuldt/ga-tools/archive/refs/heads/master.zip')
    return ga_tools


def compile_file(ga_tools, path, baud=BAUD):
    """Compile a .ga file, return the chip. baud sets unext_baud (bit time of 708serial.ga)."""
    ga_tools.clear_chips()
    ga_tools.optimize_0(True)
    ga_tools.optimize_plus(True)
    ga_tools.set_baud(baud)
    cwd = os.getcwd()
    os.chdir(os.path.dirname(os.path.abspath(path)))  # for include files
    try:
        ga_tools.include_file(os.path.basename(path))
        ga_tools.do_compile()
    finally:
        os.chdir(cwd)
    return list(ga_tools.get_chips().values())[0]


# ---------------------------------------------------------------- flash image

def spi_path():
    """Path of the bootstream from node 705, visits the 144 nodes once.

    This is the arrayForth path for SPI flash boot streams (s705, cf block
    268), extended to the SRAM nodes 7 8 9 107 that arrayForth loads apart."""
    N, E, S, W = 0, 1, 2, 3
    corners = [705, 700, 0, 6, 106, 101, 201, 207, 7, 9, 109, 108, 208, 210,
               10, 17, 117, 111, 211, 217, 317, 301, 401, 417, 517, 501, 601,
               617, 717, 706]
    path = []
    for a, b in zip(corners, corners[1:]):
        rows, cols = b // 100 - a // 100, b % 100 - a % 100
        assert not (rows and cols)
        path += [N if rows > 0 else S] * abs(rows)
        path += [E if cols > 0 else W] * abs(cols)
    return path


def check_path(path):
    coords = {705}
    c = 705
    step = (100, 1, -100, -1)
    for d in path:
        c += step[d]
        assert 0 <= c % 100 <= 17 and 0 <= c // 100 <= 7, c
        assert c not in coords, c
        coords.add(c)
    return len(coords)


def short_path():
    """Test path: only 605, 604..600 and 500 (no other boot node on the way)."""
    S, W = 2, 3
    return [S] + [W] * 5 + [S]


def first_frame_code(ga_tools, delay):
    """RAM of node 705 for the first frame: wait delay ms, speed up, go on."""
    wait = '%d for 999 for 416 for unext next next ' % (delay - 1) if delay else ''
    source = ('chip __first__\nnode 705\n: start %s%d dup spi-exec ;\n'
              % (wait, SPI_DELAY))
    return ga_tools.compile_string(source)['__first__'].node(705).assemble()


def head_frame(bs):
    """Frame that loads all the nodes of bs.path, built word for word like the
    polyForth stream of arrayForth (not like ga_tools): a node receives only
    one focusing call, a node without code never uses its RAM."""
    coords, c = [], bs.start_coord
    for d in bs.path:
        c += (100, 1, -100, -1)[d]
        coords.append(c)
    nodes = [bs.chip.node(c) for c in coords]
    root = bs.start_node()
    calls = [n.asm_word(('call', n.port_addr(d))) for n, d in
             zip([root] + nodes[:-1], bs.path)]   # call[i]: focus node i
    stream = []
    for i in range(len(nodes) - 1, -1, -1):
        node = nodes[i]
        if stream:                      # pass the rest to the next node
            stream = [PUMP[0], calls[i + 1], len(stream) - 1,
                      PUMP[1], PUMP[2]] + stream
        code = node.assemble(check_size=True)
        boot = bs.add_init_code(list(node.assemble_boot_code()), node)
        if code == [CALL_WARM] and not boot:
            stream += IDLE
        else:
            stream += (node.asm_words(bs.load_pump(len(code))) + code + boot +
                       [node.asm_word(('jump', node.start_addr()))])
    stream = [calls[0]] + stream
    return [0xAE, root.port_addr(bs.path[0]), len(stream)] + stream


def make_image(ga_tools, chip, path=None, delay=0):
    """Bytes to put at address 0 of the flash for this chip."""
    from ga_tools.bootstream import Bootstream

    class SpiBootstream(Bootstream):
        def __init__(self, chip):
            super().__init__(chip)
            self.path = spi_path()
            self.start_coord = 705

    path = path or spi_path()
    if path == spi_path():
        assert check_path(path) == 144, 'bad path'
    bs = SpiBootstream(chip)
    bs.path = path
    node = chip.node(705)
    if not node.init_io:                 # like eForth: when the boot is done,
        node.init_io = Value(DESELECT)   # node 705 deselects the flash
    head = head_frame(bs)
    tail = bs.tail_frame()
    # like eForth (cf block 290, "5 dup spi-exec"): a first frame speeds up
    # the SPI clock, then the rest of the stream is read much faster
    code = first_frame_code(ga_tools, delay) if delay else list(SPEEDUP)
    speedup = [FRAME_BIAS, 0, len(code)] + code
    head[0] = SPI_EXEC + FRAME_BIAS      # after the copy, read the next frame
    tail[0] += FRAME_BIAS                # then run the code of node 705
    return pack18(speedup + head + tail)


class Value:
    """A constant, in the form ga_tools expects for the initial io of a node."""
    def __init__(self, value):
        self.value = value

    def resolve(self):
        return self.value


def pack18(words):
    """18-bit words, most significant bit first, one after the other."""
    bits = 0
    nbits = 0
    for w in words:
        assert 0 <= w < (1 << 18), w
        bits = (bits << 18) | w
        nbits += 18
    pad = (-nbits) % 8
    bits <<= pad
    nbits += pad
    # After the boot the flash stays selected, in the middle of the read, and
    # drives pin 705.17 with the bits that follow the stream. At the next reset
    # the ROM only boots if this pin is low: follow the stream with zeros
    # (erased flash gives ones, the program would start only once).
    return bits.to_bytes(nbits // 8, 'big') + bytes(TRAILER)


def stream_name(path):
    """foo.ga or foo_.ga -> foo_stream_.bin, next to the source."""
    base = os.path.splitext(path)[0]
    return (base[:-1] if base.endswith('_') else base) + '_stream_.bin'


def build_stream(ga_tools, source, output=None, path=None, delay=0):
    """Compile source and save the flash image (the boot stream) in a file."""
    image = make_image(ga_tools, compile_file(ga_tools, source, program_baud()), path, delay)
    if len(image) > FLASH_SIZE:
        sys.exit('image too big')
    output = output or stream_name(source)
    with open(output, 'wb') as out:
        out.write(image)
    print('stream: %s, %d bytes' % (output, len(image)))
    return image


def load_stream(name):
    """Read a stream file, refuse what node 705 could not boot."""
    with open(name, 'rb') as src:
        image = src.read()
    if len(image) > FLASH_SIZE:
        sys.exit('%s is not a boot stream but a full flash image (%d bytes): write it from '
                 'a terminal with "python ga144_flash.py <port> restore <file>"'
                 % (name, len(image)))
    # the ROM boots only if the top 6 bits of the first word are in 2 .. 0x21
    if not 3 <= len(image) <= FLASH_SIZE or not 2 <= image[0] >> 2 <= 0x21:
        sys.exit('%s is not a boot stream' % name)
    return image


# ------------------------------------------------------------- flash bridge

def auto_writer():
    """Path of the writer to compile: the bit time measured by the ROM of node 708.

    flashwriter.ga times its serial bits with a fixed loop (unext_baud), right only
    for a chip at its nominal speed (the EVB002 is about 5 % fast). Its send is the
    one of 708serial.ga: put the include in place of it and let ga144_autoserial
    use the measured bit time. If that does not work, the writer is used as it is."""
    try:
        import re
        sys.path.insert(0, HERE)
        import ga144_autoserial
        with open(WRITER, encoding='utf-8') as f:
            text = f.read()
        text, n = re.subn(r': send \( n - n \).*?unext_baud for unext ;\n',
                          'include 708serial.ga\n', text, count=1, flags=re.S)
        if n != 1:
            return WRITER
        text, reason = ga144_autoserial.transform_text(text, WRITER)
        if text is None:
            return WRITER
        # the include gives the 4-byte send of 708serial.ga: keep the writer's one
        text, n = re.subn(r': send 0 _send8 drop _send8 _send8 ', ': send _send8 ', text)
        if n != 1:
            return WRITER
        text = text.replace(' : exit 1 _send8 ;', '')
        out = os.path.join(HERE, 'examples', 'flashwriter_auto_.ga')
        with open(out, 'w', encoding='utf-8') as f:
            f.write(text)
        return out
    except Exception:
        return WRITER


def checksum(data):
    """The one of node 607 (flashwriter.ga): 16-bit words, high byte first, and a 0."""
    data = data + b'\xff' * (len(data) % 2)     # as programmed (rest of the page)
    s1 = s2 = 0
    for i in range(0, len(data) + 2, 2):
        w = (data[i] << 8) | data[i + 1] if i < len(data) else 0
        s1 = (s1 + w) & 0xFFFF
        s2 = (s2 + s1) & 0xFFFF
    return [s1, s2]


class Bridge:
    """Talks to examples/flashwriter.ga running on the chip."""

    retries = 0          # transactions sent again because of lost bytes

    def __init__(self, ga_tools, port_name):
        source = WRITER if os.environ.get("GA_FIXED") else auto_writer()
        for baud in bridge_bauds():
            chip = compile_file(ga_tools, source, baud)
            self.ga = ga_tools.GA144Serial([chip], port_name, baud)
            self.port = self.ga.serial
            self.port.timeout = 3
            for attempt in range(2):     # the first boot sometimes fails
                self.ga.write_bootstream('708')
                time.sleep(1.0)
                self.port.reset_input_buffer()
                try:
                    ident = self.jedec()
                    if self.jedec() == ident:
                        print('bridge: %d baud' % baud)
                        self.identify(ident)
                        return
                except IOError:
                    pass
            self.port.close()
        raise IOError('the flash bridge does not answer (J26 must be IN, see the docstring)')

    def identify(self, ident):
        """Set the name and size of the flash installed on the board."""
        self.ident = ident
        if ident in (0x0000, 0xFFFF):
            raise IOError('no flash memory answers (id 0x%04X)' % ident)
        if ident in FLASH_CHIPS:
            self.name, self.size = FLASH_CHIPS[ident]
        else:
            self.name, self.size = 'unknown flash', FLASH_SIZE
            print('warning: unknown flash id 0x%04X, assuming 1 MB and the usual '
                  'commands (02h, 20h)' % ident)
        print('flash: %s, id 0x%04X, %d MB' % (self.name, ident, self.size >> 20))

    def tx(self, out, nin):
        """One SPI transaction: out = 16-bit words to send, nin words to read.
        Above PLAIN words the reply is the checksum of the words read (2 words)."""
        assert 1 <= len(out) and len(out) + 2 <= 0x10000 and 0 <= nin <= 0xFFFF
        words = [len(out) - 1] + list(out) + [nin]
        data = bytearray()
        for w in [len(words) - 1] + words:
            data += bytes([(w >> 8) & 0xFF, w & 0xFF])
        n = nin if nin <= PLAIN else 2
        # A fast link can lose bytes. Reads and status change nothing: ask again.
        for attempt in range(3 if out[0] >> 8 in (0x03, 0x05, 0x9F) else 1):
            if attempt:
                time.sleep(0.1)
                self.port.reset_input_buffer()
                self.retries += 1
            self.port.write(bytes(data))
            self.port.flush()
            reply = self.port.read(2 * n + 2)  # n words then a 0, low byte first
            if len(reply) == 2 * n + 2 and reply[-2:] == bytes(2):
                break
        else:
            raise IOError('no reply from the flash bridge (got %d bytes: %r)'
                          % (len(reply), bytes(reply[:8])))
        return [reply[2 * i] | (reply[2 * i + 1] << 8) for i in range(n)]

    def status(self):
        return self.tx([0x0500], 1)[0] >> 8

    def wait(self):
        for _ in range(5000):
            if not self.status() & 1:
                return
        raise IOError('flash still busy')

    def jedec(self):
        w = self.tx([0x9F00], 1)[0]     # first byte hidden by the dummy byte
        return w

    def unprotect(self):
        self.tx([0x0100], 0)            # status register (1) = 0
        self.wait()
        if self.ident == 0x6018:
            # Winbond: 01h 00 leaves status register 2 unchanged, and its CMP
            # bit inverts the protection (all protected when register 1 is 0)
            self.tx([0x3100], 0)        # status register 2 = 0
            self.wait()

    def erase(self, nbytes, addr=0):
        """Erase the sectors that hold the first nbytes, by 64 KB blocks when possible."""
        end = addr + (nbytes + SECTOR - 1) // SECTOR * SECTOR
        a = addr
        while a < end:
            op, size = (0xD800, BLOCK) if a % BLOCK == 0 and end - a >= BLOCK else (0x2000, SECTOR)
            self.tx([op | (a >> 16), a & 0xFFFF], 0)
            self.wait()
            a += size

    def program(self, data, addr=0):
        data = bytes(data) + b'\xff' * (-len(data) % PAGE)
        for a in range(0, len(data), PAGE):
            page = data[a:a + PAGE]
            if page == b'\xff' * PAGE:   # already in this state after the erase
                continue
            words = [0x0200 | ((addr + a) >> 16), (addr + a) & 0xFFFF]
            words += [(page[i] << 8) | page[i + 1] for i in range(0, PAGE, 2)]
            self.tx(words, 0)
            self.wait()

    def read(self, nbytes, addr=0):
        out = bytearray()
        n = (nbytes + 1) // 2
        step = PLAIN
        for i in range(0, n, step):
            a = addr + 2 * i
            for w in self.tx([0x0300 | (a >> 16), a & 0xFFFF], min(step, n - i)):
                out += bytes([w >> 8, w & 0xFF])
        return bytes(out[:nbytes])

    def verify(self, data, addr=0):
        """Compare the flash with data. Return None, or the offset of the first
        wrong byte. Large chunks are read by the chip, which sends a checksum."""
        for start in range(0, len(data), CHUNK):
            chunk = data[start:start + CHUNK]
            n = (len(chunk) + 1) // 2
            a = addr + start
            if n > PLAIN and self.tx([0x0300 | (a >> 16), a & 0xFFFF], n) == \
                    checksum(chunk):
                continue
            back = self.read(len(chunk), a)    # short chunk, or find the error
            if back != chunk:
                return start + next(i for i in range(len(chunk)) if back[i] != chunk[i])
            if n > PLAIN:
                raise IOError('wrong checksum at 0x%X but the data read back is right' % a)
        return None

    def listen(self, seconds):
        """Print the words sent by 708serial.ga send (4 bytes, 1 = exit)."""
        self.port.baudrate = LINK['--speed']
        end = time.time() + seconds
        self.port.timeout = 0.1
        buf = []
        while time.time() < end:
            d = self.port.read(1)
            if not d:
                continue
            if not buf and d[0] == 1:
                print('[exit]')
            elif not buf and d[0] != 0:
                print('unknown serial code', d[0])
            else:
                buf.append(d[0])
                if len(buf) == 4:
                    print(buf[1] | (buf[2] << 8) | ((buf[3] & 3) << 16))
                    buf = []

    def reset(self):
        """Pulse RTS (same as ga_tools), the chip then boots from the flash."""
        self.port.setRTS(0)
        self.port.setRTS(1)


# ---------------------------------------------------------------------- main

def main():
    args = sys.argv[1:]
    ga_tools = load_ga_tools(args)
    take_link_options(args)
    delay = 0
    if '--delay' in args:
        i = args.index('--delay')
        delay = int(args[i + 1])
        del args[i:i + 2]
    path = None
    if '--short' in args:
        args.remove('--short')
        path = short_path()
    if len(args) >= 2 and args[0] == 'stream':   # no serial port needed
        build_stream(ga_tools, args[1], args[2] if len(args) > 2 else None,
                     path, delay)
        return
    if len(args) < 2:
        print(__doc__)
        sys.exit(1)
    listen = 0
    if '--listen' in args:
        i = args.index('--listen')
        listen = float(args[i + 1])
        del args[i:i + 2]
    port_name, cmd, rest = args[0], args[1], args[2:]
    if cmd == 'reset':
        # no writer: only reset the chip and let it boot from the flash
        bridge = Bridge.__new__(Bridge)
        bridge.port = serial.Serial(port_name, LINK['--speed'])
        bridge.reset()
        bridge.listen(listen)
        bridge.port.close()
        return
    bridge = Bridge(ga_tools, port_name)
    try:
        if cmd == 'id':
            w = bridge.jedec()
            print('JEDEC id (after the first byte): 0x%04X, status 0x%02X' % (w, bridge.status()))
        elif cmd == 'dump':
            n = int(rest[0], 0) if rest else 64
            data = bridge.read(n)
            for i in range(0, len(data), 16):
                print('%06X  %s' % (i, ' '.join('%02X' % b for b in data[i:i + 16])))
        elif cmd == 'save':              # flash -> file (read only)
            n = int(rest[1], 0) if len(rest) > 1 else 65536
            if os.path.exists(rest[0]):
                sys.exit('%s already exists, not overwritten' % rest[0])
            if not 0 < n <= bridge.size:
                sys.exit('size must be 1 .. %d bytes' % bridge.size)
            data = bridge.read(n)
            if bridge.verify(data) is not None:
                sys.exit('verify FAILED, nothing saved (try a lower --speed)')
            with open(rest[0], 'xb') as out:
                out.write(data)
            print('saved %d bytes to %s' % (len(data), rest[0]))
        elif cmd == 'restore':           # file -> flash, byte for byte
            with open(rest[0], 'rb') as src:
                image = src.read()
            if not image or len(image) > bridge.size:
                sys.exit('empty file or too big')
            bridge.unprotect()
            bridge.erase(len(image))
            bridge.program(image)
            bad = bridge.verify(image)
            if bad is not None:
                sys.exit('verify FAILED at byte %d' % bad)
            print('restored and verified %d bytes' % len(image))
        elif cmd == 'erase':
            n = int(rest[0], 0) if rest else SECTOR
            if not 0 < n <= bridge.size:
                sys.exit('size must be 1 .. %d bytes' % bridge.size)
            bridge.unprotect()
            bridge.erase(n)
            print('erased %d bytes' % n)
        elif cmd == 'write':
            if rest[0].lower().endswith('.bin'):     # a stream made before
                image = load_stream(rest[0])
            else:                                    # make it, keep a copy
                image = build_stream(ga_tools, rest[0], None, path, delay)
            print('image: %d bytes (%d pages)' % (len(image), -(-len(image) // PAGE)))
            bridge.unprotect()
            bridge.erase(len(image))
            bridge.program(image)
            bad = bridge.verify(image)
            if bad is not None:
                sys.exit('verify FAILED at byte %d' % bad)
            print('verified, resetting: the program now starts from the flash')
            bridge.reset()
            bridge.listen(listen)
        elif cmd == 'reset':
            bridge.reset()
            bridge.listen(listen)
        else:
            print(__doc__)
            sys.exit(1)
    finally:
        if bridge.retries:
            print('warning: %d transactions repeated, a lower --speed may be safer'
                  % bridge.retries)
        # closing the port resets the chip (RTS drop), the program restarts from the flash
        bridge.port.close()


if __name__ == '__main__':
    main()
