#!/usr/bin/env python3
# -*- python -*-

# ::::GA*
# ::::Tools

import argparse
import builtins
import contextlib
import io
import os
import sys
import traceback

import ga_tools


def _exit(code=1):
    sys.exit(code)


# ga_tools reports an error with print() then exit(). exit() is added by the
# python "site" module, it does not exist in the PyInstaller executable. Here it
# also returns an error code.
builtins.exit = _exit


# ga_tools counts the end of a "\" comment line twice (skip_to reads the newline
# then steps back), so the line number of an error is too big by the number of
# comment lines above it.
_skip_to = ga_tools.parse.Tokenizer.skip_to


def _skip_to_counting_once(self, char, exclusive=False):
    _skip_to(self, char, exclusive)
    if exclusive and char == '\n' and not self.eof() \
            and self.text[self.index] == '\n':
        self.current_line -= 1


ga_tools.parse.Tokenizer.skip_to = _skip_to_counting_once


def fail(filename, text, code=1):
    """Stop with an error code. The message is already on stdout, repeat it on
    stderr when stdout is redirected (to foo_assembleur_.ga)."""
    sys.stdout.flush()
    if not sys.stdout.isatty():
        print('Compilation of', filename, 'failed:', file=sys.stderr)
        sys.stderr.write(text)
    sys.exit(code)


def run_reporting(filename, function):
    """Run a ga_tools step, report its errors."""
    output = io.StringIO()
    code = 0
    try:
        with contextlib.redirect_stdout(output):
            function()
    except SystemExit as e:
        code = e.code
    except Exception as e:
        code = 1
        if type(e) is Exception or isinstance(e, OSError):
            print('Exception:', e, file=output)
        else:  # crash inside ga_tools
            output.write(traceback.format_exc())
            print('ga_tools crashed. Check for an "if", "for" or "begin" which is '
                  'not terminated.', file=output)
    sys.stdout.write(output.getvalue())
    if code:
        fail(filename, output.getvalue(), code)


def compile_file(filename):
    def compile_steps():
        ga_tools.include_file(filename)
        ga_tools.do_compile()
    run_reporting(filename, compile_steps)


def check_node_sizes(filename):
    """ga_tools checks the 64 words of a node only when it builds a bootstream,
    check it also after a compilation without --port."""
    text = ''
    for chip in ga_tools.get_chips().values():
        for coord, node in sorted(chip.nodes.items()):
            size = len(node.assemble())
            if size > 64:
                text += ('Exception: node %s code is too large: %d words '
                         '(maximum 64)%s' % (coord, size, os.linesep[-1]))
    if text:
        sys.stdout.write(text)
        fail(filename, text)


print('::::GA*Tools Version', ga_tools.version)
parser = argparse.ArgumentParser()
parser.add_argument('file', nargs='?', help='input file')
parser.add_argument('--bootstream',
                    nargs=1,
                    help='Bootstream type. Default=708')
parser.add_argument('--port',
                    nargs=1,
                    help='Serial port')
parser.add_argument('--baud',
                    nargs=1,
                    default=[460800],
                    help='Serial port baud rate. Default=460800')
parser.add_argument('--json',
                    action='store_const', const=True,
                    help='Dump compiled data in json format')
parser.add_argument('--outfile',
                    nargs=1,
                    help='filename to write json data to')
parser.add_argument('--print',
                    action='store_const', const=True,
                    help='Pretty print assembled node data')
parser.add_argument('--no-listen',
                    action='store_const', const=True,
                    help='Wait for and print data from serial port')
parser.add_argument('--size',
                    action='store_const', const=True,
                    help='Count node ram usage')
parser.add_argument('--disable-0-opt',
                    action='store_const', const=True,
                    help="Don't compile '0' as 'dup dup or'")
parser.add_argument('--disable-plus-opt',
                    action='store_const', const=True,
                    help="Don't auto insert nops before + or +*")
parser.add_argument('--print-simple',
                    action='store_const', const=True,
                    help='Simple assembly output usefull for diffs')
parser.add_argument('--node',
                    nargs=1,
                    help='Selects a single node for print options')
parser.add_argument('--sim',
                    action='store_const', const=True,
                    help='Run the GA144 simulator')
parser.add_argument('--dis',
                    nargs=1,
                    help='Disassemble an 18-bit word')
parser.add_argument('--version',
                    action='store_const', const=True,
                    help='GA-tools version')
args = parser.parse_args()

if args.version is not None:
    print(':::GA*Tools', ga_tools.version)
    sys.exit(0)

if args.dis:
    word = int(args.dis[0]) & 0x3ffff
    print(word, '   ', ga_tools.disasm_to_str(word))
    sys.exit(0)

print_json = args.json is not None
print_pretty = args.print is not None or args.print_simple is not None
print_size = args.size is not None
select_node = None
outfile = args.outfile[0] if args.outfile else None

if args.node:
    select_node = int(args.node[0])
    if not ga_tools.valid_coord(select_node):
        print('Invalid --node coordinate:', select_node)
        sys.exit(0)

ga_tools.optimize_0(args.disable_0_opt is None)
ga_tools.optimize_plus(args.disable_plus_opt is None)

if not args.file:
    parser.print_help()
    sys.exit(0)

ga_tools.set_baud(int(args.baud[0]))

compile_file(args.file)

chips = list(ga_tools.get_chips().values())

if len(chips) > 2:
    raise Exception('More than 2 chips are not supported yet')

multiple_chips = len(chips) > 1
if not chips:
    sys.exit(0) # empty file

bootstream_type = args.bootstream
if bootstream_type is None:
    bootstream_type = '708-300' if multiple_chips else '708'
else:
    bootstream_type = args.bootstream[0]

if print_size:
    for chip in chips:
        chip.print_size(multiple_chips)
    sys.exit(0)

def do_pretty_print():
    ga_tools.print_nodes(args.print_simple is not None, select_node)

if print_pretty:
    do_pretty_print()
    sys.exit(0)

if args.sim is not None:
    if multiple_chips:
        print('Multiple chips are not supported in simulation')
        sys.exit(0)
    import tempfile
    print_json = True
    outfile = tempfile.NamedTemporaryFile().name

if print_json:
    #TODO: json for multiple chips
    chip = chips[0]
    import json
    bs = None
    if args.bootstream is not None:
        bs = bootstream_type
    data = ga_tools.chip_json(chip, bs, args.sim is not None)
    data['version'] = ga_tools.version
    data['file'] = os.path.abspath(args.file)
    dump = json.dumps(data)
    if outfile:
        f = open(outfile, 'w')
        f.write(dump)
        f.close()
    else:
        print(dump)
    if args.sim is None:
        sys.exit(0)

if args.sim is not None:
    import subprocess
    subprocess.call(["ga-sim", outfile])
    sys.exit(0)

if not args.port:
    do_pretty_print()
    check_node_sizes(args.file)
    sys.exit(0)

check_node_sizes(args.file)

try:
    serial = ga_tools.GA144Serial(chips, args.port[0], args.baud[0])
    serial.write_bootstream(bootstream_type)
except Exception as e:  # port busy or missing, bootstream error
    print('Exception:', e)
    fail(args.file, 'Exception: %s' % e + os.linesep[-1])

if args.no_listen is None:
    serial.listen()