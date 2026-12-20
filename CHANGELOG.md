# Change Log

All notable changes to the "ga144" extension are documented in this file.

## [Unreleased]

## [1.19.1] - 2026-12-20

### Fixed
- Linux: the launcher scripts make `ga144_script/linux/ga` and `gaparser2` executable when needed
  (a vsix packaged on Windows installs them without the exec bit, Compile and Send then failed).

## [1.19.0] - 2026-12-19

### Added
- EVB002, Host and Target chips (new README section "EVB002 : the Host and Target chips"):
  - `ga144_target.py COM8 COM10 foo_.ga [--both] [--time] [--listen N] [--timing P]` boots the
    Host with a two-chip program (`chip host`, `chip target`) and reads the Target on USB port C.
  - `examples/target_sync.ga`: the Host boots the Target over the synchronous link (nodes 300).
  - `examples/target_serdes.ga`: SERDES Host 701 to Target 001, 250001 words checked.
  - `examples/target_serdes_rev.ga`, `target_serdes_rev2.ga`: SERDES Target 001 to Host 701.
  - `examples/target_calcule.ga`: the Target computes squares, the Host adds and prints them.
  - `examples/bridge.ga`, `bridge_long.ga`: the transparent port bridge of AB006 between node 400 of the Host and node 400 of the Target.
  - `examples/ganglia.ga` + `source_python/gen_ganglia.py`: surface of Ganglia Mark 2 (AN017) on the Host chip, source-routed frames, read/turn/write on nodes without code.
  - `examples/ganglia_bridge.ga` + `source_python/gen_ganglia_pont.py`: ganglia on the Target driven by the Host through the AB006 bridge (both directions).
  - `ga144_target.py` appends `warm` to the code of the ga_tools loader nodes (Host 608..600, 500, 400, 300), so a Host program may define code in 300 or 400.
  - `examples/serdes_buffer.ga`: the AB005 delay line used as a SERDES receive buffer (burst of 150 words).
  - `examples/delayline.ga`: delay line of AB005 (nodes 601, 600, 700 as a FIFO of 192 words, port execution only).
  - `examples/target_big_host.ga`, `target_big_prog.ga` and `source_python/gen_serdes_boot.py`: a bigger
    Target program (up to 64 words) sent through the SERDES, the frame is kept in the RAM of Host node 601
    and read by node 701 with port execution.
  - `examples/target_serdes_boot.ga`: the Target is booted through the SERDES (reset by Host node 500,
    boot frame sent by node 701); `ga144_target.py` also accepts a file with only `chip host`
    (plain `708` stream) and has `--reset-target` (RTS of the Target port).

## [1.18.2] - 2026-12-18

### Fixed
- **Flash** and **Stream** use the speed and the chip timing (`myExtension.TerminalSpeed`,
  `myExtension.ChipTiming`) when they compile the program: a program started from the flash
  has no PC to measure the bit time, so on a chip faster than nominal (EVB002, about +6 %)
  its serial output was shifted. `ga144_flash.py` takes `--speed N` and `--timing P`
  (stream, write, reset --listen). `fibonacci` started from the flash prints the right
  numbers on an EVB002 (`--timing 6`, Winbond flash) and on the homemade kit (`--timing 0`).

## [1.18.1] - 2026-12-18

### Changed
- `ga144_flash.py` (`id`, `dump`, `save`, `write`...) uses the bit time measured by the ROM of
  node 708, like Send and Terminal, so it also works on a chip that is not at its nominal
  speed (EVB002, about 5 % fast). Falls back to the fixed bit time if the writer cannot be
  transformed.

### Added
- `polyforth.bin` (SST25WF080B, first 64 KB) and `polyforth_evb002.bin` (Winbond W25Q128FW,
  16 MB) in the repository: backups of the flash of the two boards. Writing to the Winbond W25Q128FW was tested on an EVB002 (144 KB rewritten and verified, polyForth restarts).

### Documentation
- README: flash backups table, Winbond read test. New section "Windows one-time setup" (Device Manager started as administrator
  with PowerShell, USB transfer sizes 128/128, latency timer 1 ms, *Set RTS On Close*,
  *Disable Modem Ctrl At Startup*).

## [1.18.0] - 2026-12-17

### Changed
- **Send** and **Terminal** work on any board and at any speed without adjustment: the
  serial words of `708serial.ga` and `708recv.ga` are compiled to use the bit time measured
  by the ROM of node 708 at boot (`ga144_autoserial.py`). Programs are not modified. Flash,
  Stream and programs with their own `708serial.ga` keep the fixed bit time.
- **Test GA144** only looks for the speed, the chip timing search is gone.
  `myExtension.ChipTiming` is only used by programs with a fixed bit time.

## [1.17.1] - 2026-12-17

### Fixed
- **Send** uses the speed and the chip timing saved by **Test GA144**. It listened at 460800
  baud without correction and stopped with `unknown serial code: 128` on an EVB002.
- **Send**, **Terminal** and **Test GA144** forget the bytes sent by the previous program. A
  program that does not stop after `exit` (`fibonacci.ga`) spoiled the next answer.

## [1.17.0] - 2026-12-17

### Added
- **Test GA144** asks for the speed in a menu: automatic (from 921600 baud down to the
  first reliable speed), 921600, 460800, 230400 or 115200 baud.
- **Test GA144** measures the timing of the chip, which has no crystal, and corrects it:
  boards a little fast or slow (seen on an EVB002) gave wrong bytes at 460800 baud.
- Settings `myExtension.TerminalSpeed` (default 460800) and `myExtension.ChipTiming`
  (default 0 %), saved by the test and used by **Terminal**. `ga144_terminal.py` has the
  options `--speed` and `--timing`.

## [1.16.3] - 2026-12-17

### Fixed
- **Configuration Serial Port**: the new port is confirmed only once it is really saved.
  When VS Code cannot write the user settings (e.g. syntax error in `settings.json`), an
  error is shown with a button to open the file; before, the old port was silently kept.
  A warning is shown when the workspace settings impose another port.

## [1.16.2] - 2026-12-16

### Changed
- **Test GA144** also shows the received and expected bytes when the test succeeds.

## [1.16.1] - 2026-12-16

### Added
- **Test GA144**: when the answer is wrong, the output shows the bytes received at each
  attempt (count and first 48 bytes, in hex) and the expected bytes.

## [1.16.0] - 2026-12-16

### Added
- **Test GA144** button in the *Config serial* view (`ga144_test.py`): opens the serial
  port, boots a tiny program in node 708 and reads back four words. Needs only `pyserial`.
  It also shows the FTDI driver settings (Windows: USB transfer sizes, latency timer, the
  two RTS / modem control options; Linux: latency timer) and warns when they differ.

## [1.15.2] - 2026-12-12

### Fixed
- `gaparser2`: the library directory (`-dl`) is now joined with `os.path.join`, as the
  source directory already was, so a path without trailing separator works.
- Windows `gaparser2.exe` rebuilt with these path fixes (output identical on 64 examples).
- Linux `gaparser2` rebuilt with the same fix (output identical on 62 examples).

## [1.15.1] - 2026-12-12

### Changed
- README: Linux one-time setup section (serial port access, FTDI latency timer).

## [1.15.0] - 2026-12-12

### Added
- Linux support: all commands (Pre-Compile, Compile, Send, Terminal, Stream, Flash)
  now work on Linux.

### Fixed
- `gaparser2.py`: path separator bug — `-d examples` without trailing slash now works
  (replaced bare string concatenation with `os.path.join`).
- `extension.js`: use `python3` on Linux/macOS instead of `python` (which does not
  exist on most Linux distributions).

### Changed
- Linux binaries `ga144_script/linux/gaparser2` and `ga144_script/linux/ga` rebuilt
  with PyInstaller 6.22.3 / Python 3.12.

## [1.14.2] - 2026-12-08

### Added
- `ga144_flash.py` recognises the installed flash by its id (SST25WF080B, 1 MB, or
  Winbond W25Q128FW, 16 MB) and limits `save`, `restore` and `erase` to its size.
- Winbond: status register 2 is also cleared before writing (not tried on a real chip).
- README: section "Version 1.14.2" (what's new, installation from the VSIX, usage).

### Changed
- README: the extension is deployed on Windows only for now (Linux later). Debug mode is
  not available yet, it will come in a later version.

## [1.14.1] - 2026-12-08

### Fixed
- Toggle comment (Ctrl+/) inserts `\` instead of `#`, block comment uses `( )`.

### Removed
- Examples which did not work: `prime`, `boutoninput`, `inputwakeup`.

## [1.14.0] - 2026-12-08

### Added
- 8 band spectrum analyzer for the INMP441: example `spectre`, display
  `ga144_spectre.py`, also in **Terminal**.

## [1.13.2] - 2026-12-08

### Added
- Examples `portpoll` (see whether a neighbour is writing without waiting for it) and
  `multiport` (sleep on two ports at once).

## [1.13.1] - 2026-12-08

### Added
- Example `i2sled`: the brightness of the LED on 500.17 follows the sound level.

## [1.13.0] - 2026-12-08

### Added
- INMP441 I2S microphone (SCK 517.17, WS 417.17, SD 317.17): include file `i2snodes.ga`,
  level meter `i2smic` (script `ga144_inmp441.py`, also in **Terminal**), recording through
  the SRAM to a WAV file `i2srec` (script `ga144_wav.py`).
- IIR high pass computed by the GA144: include file `iirnodes.ga`, example `i2sfilt`.

## [1.12.0] - 2026-12-07

### Added
- Example `i2cpress`: BMP280 temperature and pressure. `ga144_bmp280.py` also shows
  the altitude in the standard atmosphere.

## [1.11.0] - 2026-12-07

### Added
- I2C master on SCL = 317.17 and SDA = 217.17: `i2cnodes.ga`, examples `i2cscan`,
  `i2cid` and `i2ctemp` (BMP280 temperature), PC script `ga144_bmp280.py`.
- **Terminal**: a program with the line `\ terminal: bmp280` shows degrees instead of
  raw numbers.

## [1.10.0] - 2026-12-04

### Added
- `gpio`: pin wakeup words `wake.h`, `wake.l`, `wake.db`, `wake.press`, `wake.release`.
- Examples `bouton600` (push button read in a loop) and `wakeup600` (node sleeping until
  the button changes), button between 1.8 V and 600.17.
- FIR filter on the analog node 617: examples `fir617_loop`, `fir617_ma8`, `fir617_param`,
  PC scripts `ga144_fir.py` and `ga144_fir_param.py`.
- README: FIR filter, table of the tests and programs.

### Changed
- `ga144_terminal.py`: functions `compile_file` and `boot`, used by the FIR scripts.
- Result files (`*.csv`, plots) are no longer packaged.

## [1.9.2] - 2026-12-02

### Fixed (Windows `ga.exe`)
- Wrong line number in compile errors: `ga_tools` counted each `\` comment line twice.

## [1.9.1] - 2026-12-02

### Fixed (Windows `ga.exe`, rebuilt from `source_python/ga.py`)
- Compile errors were hidden behind `NameError: name 'exit' is not defined`.
- With **Compile**, the error is also shown in the terminal (not only in
  `foo_assembleur_.ga`) and the task fails.
- A node larger than 64 words is reported by Compile, not only by Send.

## [1.9.0] - 2026-12-02

### Added
- Libraries made from the arrayForth ROM blocks (cf.html 1382-1438): `rom` (RAM copies of
  the math ROM), `async` (18-bit serial reception, automatic baud rate), `spi` (flash
  reading from node 705), `analog` (ADC and DAC), `onewire`, `sync` (synchronous link).
- `maths`: `f17*` and `tri`.
- `ga144_terminal.py --words`: send 18-bit words.
- Examples `interp708`, `fir708`, `echo18`, `spiflash`, `adc617`, `dac617`, `onewire517`,
  `sync300`, `sync_pins`.
- README: libraries, terminal.

### Removed from the package
- The old `ga144_vscode/` folder and the generated files of `examples/` (pre-compile
  an example before `Send`).

### Not tested
- `ow.rcv`, `s.send` on real pins, `r.recv18` on a pin other than 708.17.

### Known issues
- The Linux `gaparser2` binary is still an older build.

## [1.8.0] - 2026-12-02
- GA144 Flash File: choose a `.bin` file to write into the flash.

## [1.7.0] - 2026-12-02
- GA144 Stream saves the boot stream in a file, Flash writes this stream.

## [1.6.0] - 2026-12-02
- GA144 Flash: write a program into the SPI flash (`ga144_flash.py`).
- `ga144_rts.py`: test of the reset line.

## [1.5.0] - 2026-11-30
- GA144 Terminal (keys to the GA144, decoded output, `ga144_terminal.py`).
- `708recv.ga`, new words in the libraries, rewritten library pre-processor
  (the last definition of each library was dropped).

## [1.3.0]
- Compilation with CTRL + Shift + B.

## [1.1.0]
- Highlighting fix: numbers other than node numbers.

## [1.0.0]
- Initial release.
