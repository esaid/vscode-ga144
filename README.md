# GA144 README
this extension lets you highlight text in your editor for GA144 code.

Alternative tools for the GA144 multi-computer chip using Python3 :
https://github.com/mschuldt/ga-tools

here a documentation about GA144 :
https://www.elektormagazine.com/labs/ga144-forth-144-processeurs-programmable-en-langage-forth

Chips and evaluation boards GreenArrays Products :
https://www.greenarraychips.com/home/products/index.php


ArrayForth tutorial :
http://esaid.free.fr/tutoriel_arrayforth/tutoriel_arrayforth.html

homemade your board :
http://esaid.free.fr/tutoriel_arrayforth/Ga144_pcb/Ga144_kit.html

The examples, libraries and ROM explained (code and explanations side by side) :
[exemples.html](https://esaid.github.io/vscode-ga144/documentation/exemples/exemples.html) (français),
[examples.html](https://esaid.github.io/vscode-ga144/documentation/exemples/examples.html) (English).
See "Documentation of the examples (HTML)" below.


## Version 1.27.0

This version of the GA144 extension for VS Code brings much more than syntax highlighting:
you can now write, compile, simulate, send and flash GA144 programs without leaving the
editor.

> **Windows and Linux.** The extension has been tested on both Windows and Linux (Ubuntu).
>
> **Debug mode is not available yet.** It will come in a later version.

### What's new

- **Compressed audio in the flash (1.27.0).** Four times longer, and a **Flash audio** button.
- **Stream audio button (1.27.0).** Choose an audio file in the view *Send*.
- **Stereo streaming (1.26.0).** `stream.py --stereo`, at 921600 baud.
- **Audio streaming (1.25.0).** The PC sends a file to the chip while it plays it (mono, ADPCM). See "Stream an audio file from the PC".
- **Audio from the flash (1.24.0).** The kit plays a song stored in its SPI flash, without a PC. See "Play from the SPI flash, without the PC".
- **Audio (1.23.0).** PCM5102A DAC on the GA144 : sine, and playback of an audio file (mono or stereo) from the SRAM. See "Audio : PCM5102A I2S DAC".
- **SRAM tests (1.22.0).** Address lines, whole memory and speed of the external SRAM, compared with the PSRAM. See "External SRAM : test and speed".
- **ISSI IS25WP128 flash (1.21.1).** Recognised by `ga144_flash.py` (16 MB), and a clearer message when a full flash
  image is given to **Flash**.
- **PSRAM library, a test on one board (1.21.0).** `require psram` drives an 8 MB APS6404L on a hand-wired kit,
  up to 5.1 MB/s. **The SRAM must not be mounted** (nodes 007 and 008). See "PSRAM APS6404L on kit2 (test)".
- **eForth and polyForth on the homemade kit (1.20.0).** Terminal on pins 100.17 and 200.17; the kit has its own
  eForth image, `eforth_kit.bin`. See "eForth in the SPI flash".
- **Faster flash tool (1.20.0).** Erase by 64 KB blocks, blank pages skipped, up to 921600 baud, verification
  computed in the chip.
- **More Ganglia and a HTML documentation (1.20.0).** Crossing paths, several reply words, a polling idle loop;
  all the examples, libraries and the ROM documented in French and English.
- **Linux fix (1.19.1).** Compile and Send make the bundled Linux binaries executable when needed
  (a vsix packaged on Windows installed them without the exec bit).
- **EVB002, two chips (1.19.0).** `ga144_target.py` boots a Host + Target program, reads both
  USB ports and can reset the Target; new examples for the sync link, the SERDES (both directions,
  boot of the Target), delay lines (AB005), port execution (AB004), the transparent bridge (AB006)
  and Ganglia Mark 2 (AN017), also on the Target through the bridge. See "EVB002 : the Host and Target chips"
  and "Ganglia Mark 2 (AN017)".
- **Flash and the chip timing (1.18.2).** A program started from the flash has no PC to
  measure its bit time. **Flash** and **Stream** now use `myExtension.ChipTiming` (about
  +6 for an EVB002), so the serial output is right on a chip that is not at its nominal
  speed. In a terminal: `ga144_flash.py COM8 write foo_.ga --timing 6`, then
  `ga144_flash.py COM8 reset --listen 10 --timing 6` with J26 OUT.
- **Flash on any board (1.18.1).** `id`, `dump`, `save` and `write` of `ga144_flash.py` use the
  bit time measured by the ROM of node 708, so they work on the EVB002 (chip about 5 % fast)
  as on the homemade kit. Before, the flash bridge did not answer on the EVB002.
- **A more complete library.** Write `require <lib>` in your source file and the
  pre-processor adds only the words you use. There are now 12 libraries: `delay`, `gpio`
  (pin wakeup included), `logic`, `maths`, `rom` (RAM copies of the math ROM), `async`
  (18-bit serial reception with automatic baud rate), `spi` (flash reading), `analog` (ADC
  and DAC), `onewire`, `sync`, `wire` and `debug`. Several of them are built from the
  arrayForth ROM blocks. Each library file documents the stack effect and the conditions of
  use of its words.
- **More concrete examples.** More than 60 examples were run on a real evaluation board.
  Each one says what wiring it needs:
  - blink, PWM, push button and pin wakeup
  - an FIR filter on analog node 617 (DAC → ADC → filter → PC, with plots)
  - an I2C master (bus scan, BMP280 temperature, pressure and altitude)
  - the INMP441 I2S microphone (level meter, WAV recording through the SRAM, IIR high-pass
    filter, 8-band spectrum analyzer)
  - the SPI flash, 1-wire and a synchronous link
- **Test GA144.** One click checks the link between the PC and the chip (port, FTDI driver
  settings, both directions, speed) and saves the speed for Send and Terminal.
- **Any board, any speed.** Send and Terminal use the bit time measured by the chip at boot,
  so the same program works on every board without adjustment.
- **Terminal.** It boots your program and keeps the serial port open. What node 708 sends
  is decoded and shown, and the keys you type go to the chip.
- **Flash.** It writes your program into the board's SPI flash, so it starts at power-up.
  The SST25WF080B (1 MB) and the Winbond W25Q128FW (16 MB) are detected automatically.
- **Python helper scripts** for the PC side (FIR, BMP280, microphone, WAV, spectrum, flash).
- **Fixes.** Compile errors now show the right line number, and Ctrl+/ comments lines
  with `\`.

### Installation

1. Install **Python 3**. It is needed for everything, including **Compile**. On Windows,
   check **Add Python to PATH** in the installer (the extension runs `python`, and
   `python3` on Linux).
2. Download the latest `ga144-x.y.z.vsix` file from the repository.
3. In VS Code, press **Ctrl+Shift+P** and choose **Extensions: Install from VSIX…**.
4. Select the `.vsix` file and reload VS Code if asked.
5. Optional: choose the **GA144 Default Theme (dark)** color theme.
6. For **Terminal**, **Stream** and **Flash** only (**Compile** and **Send** do not need
   them), install the two Python packages. On Windows:

       python -m pip install pyserial https://github.com/mschuldt/ga-tools/archive/refs/heads/master.zip

   On Linux:

       python3 -m pip install pyserial https://github.com/mschuldt/ga-tools/archive/refs/heads/master.zip

### Linux one-time setup

**Serial port access** — by default only root can read/write `/dev/ttyUSB0`. Either add
yourself to the `dialout` group (log out and in again afterwards) :

    sudo usermod -aG dialout $USER

or let the extension fix it for you: click **Send** or **Terminal**, the extension detects
the problem and offers `sudo chmod a+rw` or the `dialout` group fix.

**USB serial latency** — the FTDI chip used on the board has a 16 ms latency timer by
default on Linux, making the Terminal feel sluggish. Set it to 1 ms permanently with a
udev rule (run once, effective after the next USB plug-in) :

    echo 'ACTION=="add", SUBSYSTEM=="usb-serial", DRIVER=="ftdi_sio", ATTR{latency_timer}="1"' | sudo tee /etc/udev/rules.d/99-ftdi-latency.rules
    sudo udevadm control --reload-rules && sudo udevadm trigger

After that the latency is set automatically every time the board is plugged in.

### Windows one-time setup

The FTDI driver of the board has default settings (latency 16 ms, large transfer sizes) that
make the Terminal sluggish, and RTS/modem control settings that can reset the chip when a
program opens or closes the port. Set them once; **Test GA144** then shows `OK` for each line.

1. Open a **Windows PowerShell** and start the Device Manager as administrator (accept the
   UAC prompt):

       Start-Process devmgmt.msc -Verb RunAs

2. Expand **Ports (COM & LPT)**, double-click **USB Serial Port (COMx)** (the port set in
   *Config serial*), then the **Port Settings** tab and the **Advanced...** button.
3. Set:

   | Setting | Value |
   |---|---|
   | USB Transfer Sizes, Receive (Bytes) | 128 |
   | USB Transfer Sizes, Transmit (Bytes) | 128 |
   | Latency Timer (msec) | 1 |
   | Set RTS On Close | checked |
   | Disable Modem Ctrl At Startup | checked |

   Leave the other options as they are (no *Serial Enumerator* change needed).
4. Click **OK** twice, then unplug and plug the USB cable again (or disable and enable the
   port in the Device Manager) so the driver takes the new values.
5. Check with **Test GA144** (next section): the lines *USB receive size*, *USB transmit
   size*, *Latency timer* and *Set RTS on close + disable modem control at startup* must
   end with `OK`.

The settings are stored per USB port: if you plug the board into another USB socket, Windows
creates a new COM port and you must repeat the steps for it.

### Test the connection

**Test GA144**, in the *Config serial* view (or **Ctrl+Shift+P**, *GA144 Test*), checks that
the PC and the chip communicate:

1. it asks for the speed in a menu: **Automatic**, 921600, 460800, 230400 or 115200 baud,
   and opens the configured serial port,
2. it shows the settings of the FTDI driver,
3. it resets the chip, boots a tiny program in node 708 and checks the values the program
   sends back, which tests both directions of the link,
4. with **Automatic** it starts at 921600 baud and goes down until a speed is reliable,
5. it saves the speed it has checked, **Send** and **Terminal** use it.

Running the test is not required: **Send** and **Terminal** work at 460800 baud by default.

It only needs Python 3 and `pyserial` (no `ga_tools`, nothing to compile). The program
running in RAM is lost, the SPI flash is not touched.

When everything is right, the *GA144 Test* output shows:

    1. Port COM12: open
       USB receive size: 128 bytes  OK
       USB transmit size: 128 bytes  OK
       Latency timer: 1 ms  OK
       Set RTS on close + disable modem control at startup: checked  OK
    2. Read from the GA144
       921600 baud
          received  17 bytes: 00 90 00 00 00 39 30 00 00 55 55 01 00 aa aa fe 01
          expected  17 bytes: 00 90 00 00 00 39 30 00 00 55 55 01 00 aa aa fe 01
          10 reads out of 10 correct
    OK: the GA144 communicates on COM12 at 921600 baud

**Reading the bytes.** The test shows the bytes received and the expected ones, whether it
succeeds or not. Each value comes as 4 bytes: `00`, then the value, low byte first.

| Bytes | Value | |
|---|---|---|
| `00 90 00 00` | 144 | `0x90` |
| `00 39 30 00` | 12345 | `0x3039` |
| `00 55 55 01` | `0x15555` | alternating bits `0101...` |
| `00 aa aa fe` | `0x2AAAA` | alternating bits `1010...` (`fe` and not `02`: the sign bit is extended) |
| `01` | `exit` | end of the program |

**Any board, any speed.** The GA144 has no crystal and its speed differs a little from one
chip to another, so a bit time written in the program is right for some boards only. There
is nothing to adjust: to boot the chip, the ROM of node 708 measures the duration of a bit
sent by the PC, and **Send** and **Terminal** compile `708serial.ga` and `708recv.ga` so that
they use this measure. Your program does not change, `include 708serial.ga` as usual. The
same program was checked from 115200 to 921600 baud on a homemade kit and on an EVB002,
whose chip is about 5 % fast.

The bit time stays fixed (`unext_baud`, for the chosen speed) in these cases:

- a program started from the SPI flash (**Flash**, **Stream**): there is no PC to measure,
- a `708serial.ga` or `708recv.ga` of your own, different from the one of `examples/`,
- a program for two chips, or with no room left in node 708.

| Setting | Default | |
|---|---|---|
| `myExtension.TerminalSpeed` | 460800 | speed of **Send** and **Terminal** |
| `myExtension.ChipTiming` | 0 | for a program started from the flash (**Flash**, **Stream**) or with a fixed bit time: correction (%) of the bits sent by a chip faster (+) or slower (-) than nominal (about +6 for an EVB002) |

**Driver settings.** A setting that differs is shown as `WARNING` with the expected value,
it does not make the test fail. On Windows they are changed in the Device Manager, started
as administrator: *Ports (COM & LPT)*, *USB Serial Port*, *Properties*, *Port Settings*,
*Advanced* (step by step: [Windows one-time setup](#windows-one-time-setup)):

| Setting | Expected |
|---|---|
| USB Transfer Sizes, Receive (Bytes) | 128 |
| USB Transfer Sizes, Transmit (Bytes) | 128 |
| Latency Timer (msec) | 1 |
| Set RTS On Close | checked |
| Disable Modem Ctrl At Startup | checked |

On Linux only the latency timer exists, see [Linux one-time setup](#linux-one-time-setup).

**If the test fails:**

| Message | What to do |
|---|---|
| `COM12 does not exist` | Plug in the board and choose one of the ports listed in the message. |
| `COM12 is already used by another program` | Close the other program (serial monitor, another terminal). |
| `access to /dev/ttyUSB0 denied` | Linux: add yourself to the `dialout` group. |
| `pyserial is missing` | `python -m pip install pyserial` (`python3` on Linux). |
| `the GA144 does not answer` | Check the power, jumper J26 (IN), USB port A and the RX wire. |
| `receives data, but it is wrong` | Check the wiring (RX wire) and try again. The output shows the bytes received at each attempt and the expected ones. |

### Usage

1. **Set the serial port.** Click the *Config serial* icon in the activity bar, or run
   **GA144 Configuration Serial Port**. Enter the programming port of the board (USB
   port A), for example `COM12`.
   Then click **Test GA144** in the same view (see [Test the connection](#test-the-connection)).
2. **Write your code** in a `.ga` file. Add `require delay`, `require gpio`, etc. to use
   the libraries.
3. **Compile** with **Ctrl+Shift+B** or the *Compile* view. The pre-processor creates
   `foo_.ga` and errors appear in the terminal with their line number.
4. **Send** the program to the chip with the *Send* view. It runs at once and is lost at
   the next reset.
5. **Terminal** shows what the chip sends back and lets you type input.
6. **Flash** stores the program permanently. Put jumper J26 IN to write, then J26 OUT and
   press reset: the program now starts from the flash.

A good first step is to open an example from the `examples/` folder (`blink500.ga`, then
`fibonacci_key.ga` or `i2cscan.ga`), compile it, and send it.

Feedback and bug reports are welcome on GitHub: https://github.com/esaid/vscode-ga144


## Features
![Screenshoot](images/example.png)

## Requirements
* Python 3 on the PATH (`python` on Windows, `python3` on Linux), needed for all commands.
* `pyserial` and `ga_tools` for **Terminal**, **Stream** and **Flash**.
* The extension itself is installed from the `.vsix` file (**Ctrl+Shift+P**,
  **Extensions: Install from VSIX…**), see [Installation](#installation).

## Extension Settings
### compilation CTRL + Shift + B
select PreCompiler_ga144_code  ( use gaparser2 )   and after Compiler_ga144_code ( use ga-tools )
or select  
### GA144 Compilation All
works on Windows and Linux

Extension GA144 select the theme 

## Libraries : `require`

Write `require <lib>` in `foo.ga` and use the library words. The pre-processor (`gaparser2`)
creates `foo_.ga`, the file which is compiled.

* a library word **alone on its line** is appended once to the program and called
* a library word **inside a line** is inlined (except words with an early `;`, which are called)
* library words are appended to the **last node** of the source : put the node which uses
  them last
* a word that you define yourself replaces the library word of the same name
* a node has only 64 words of RAM

| library | contents | where |
|---------|----------|-------|
| `delay` | pauses, `us` `ms` `5ms` `100ms` `1s`, short loops | any node |
| `gpio` | `io.h` `io.l` `io.tog` `wait.h` `wait.l` `blink` `pwm`, pin wakeup `wake.h` `wake.l` `wake.press` `wake.release` | node with a pin .17 |
| `logic` | shifts, `ior` `xor`, comparisons, `bit` `popcnt` `rol` `ror` | any node |
| `maths` | `*` `/mod` `u*` `muldiv` `sqrt` `f*` `cos` `sin` `rnd` `f17*` `tri`, double precision `+u` `+d` `-d` `+s` ... | ordinary nodes (some words use the math ROM) |
| `rom` | RAM copies of the math ROM : `r.taps` `r.interp` `r.cos` `r.f*` ... | node 708 and other boot nodes |
| `async` | reception of 18-bit words, automatic baud rate : `recv18` `recvn`, RAM copy `r.recv18` | node 708 (RAM copy : other nodes with a pin .17) |
| `spi` | read the SPI flash : `spi.cmd` `spi.in` `spi.read` `spi.stop` | node 705 |
| `analog` | ADC and DAC : `dac!` `adc.sam` `adc.pin` `adc.vdd` `adc.vss` `adc.mv` | analog nodes 117 617 709 713 717 |
| `onewire` | 1-wire 18-bit words : `ow.send` `ow.rcv` `ow.arcv` | nodes with a pin .17 |
| `sync` | synchronous link, clock .17 data .1 : `s.idle` `s.send`, RAM receivers `r.sget` `r.scopy` | nodes with pins .17 and .1 |
| `wire` | pass-through between ports | any node |

Each file of `Libraries/` documents the stack effect and the conditions of its words.

**Not tested yet :** `ow.rcv` (needs an external wire), `s.send` driving real pins (tested
through ports only), `r.recv18` on a pin other than 708.17.

### Examples for the ROM libraries
These were run on an evaluation board.

| example | what it does | wiring |
|---------|--------------|--------|
| `interp708.ga` | interpolation in node 708 (`rom`) | none |
| `fir708.ga` | FIR filter in node 708 (`rom`) | none |
| `echo18.ga` | echo of 18-bit words (`async`), run with `--words` (see Terminal) | none |
| `spiflash.ga` | JEDEC id and first bytes of the flash (`spi`) | J26 in |
| `adc617.ga` | ADC readings of node 617 (`analog`) | none |
| `dac617.ga` | DAC sweep measured by the ADC (`analog`) | J21.1 - J21.2 and 75 ohm to ground |
| `onewire517.ga` | 1-wire from node 517 to node 617 (`onewire`) | none, leave J21.3 free |
| `sync300.ga` | synchronous link simulated through ports (`sync`) | none |
| `sync_pins.ga` | synchronous link on real pins, received by node 300 | J21.3 to 300.17, J21.4 to 300.1 |

## Terminal : keys to the GA144 and decoded output

`Terminal` (Send view) boots the compiled `foo_.ga` and keeps the serial port open : the
words sent by node 708 are printed, the keys you type are sent to node 708
(`708recv.ga`, example `fibonacci_key.ga`). It needs `pyserial` and `ga_tools` (see Flash,
Requirements). Only one program can use the serial port at a time.

    python ga144_terminal.py COM12 examples/fibonacci_key_.ga
    python ga144_terminal.py COM12 examples/echo18_.ga --words
    python ga144_terminal.py COM12 examples/echo18_.ga --words --speed 921600 --timing 4

With `--words` (from a terminal only) you type numbers (decimal or `0x...`) and Enter, each
one is sent as an 18-bit word, read with `recv18`.

## FIR filter on the analog node 617

A signal generated in the chip goes out of the DAC (617.ao), comes back through the ADC
(617.ai) and is filtered by an 8-tap FIR (ROM `taps`) in node 616. The results are sent to
the PC.

**Wiring** : jumper J21.1 - J21.2 (617.ao pin 63 to 617.ai pin 61) and a **75 ohm** load
resistor from these pins to ground (without it the ADC saturates). J26 in.

| program | PC script | what it does |
|---------|-----------|--------------|
| `fir617_loop.ga` | `ga144_fir.py` | step 1, DAC to ADC loop without filter |
| `fir617_ma8.ga` | `ga144_fir.py` | step 2, fixed 8-tap moving average |
| `fir617_param.ga` | `ga144_fir_param.py` | step 3, coefficients and signal sent by the PC |

Pre-compile the program (`require analog`, with **Compile** in VS Code, or with the command
below from the sources), then run the script from the folder which contains it.
It needs `pyserial` and `ga_tools` (see Flash, Requirements), `matplotlib` is optional (plots).

    python source_python/gaparser2.py -dl Libraries/ -d examples/ -f fir617_param.ga
    python ga144_fir_param.py COM12 --filtre passe-bas --fc 0.1 -i

    python ga144_fir.py COM12 examples/fir617_ma8_.ga

Options of `ga144_fir_param.py` (messages and option names are in French) :

| option | meaning | default |
|--------|---------|---------|
| `--filtre` | `moyenne` (moving average), `passe-bas` (low pass), `passe-haut` (high pass), `direct` (no filtering) | `moyenne` |
| `--fc` | cut-off of the low pass, cycles per sample, 0 to 0.5 | 0.1 |
| `--coefs c0 ... c7` | 8 free coefficients, each -1 to 1, sum of absolute values at most 3 | |
| `--offset` | mean level of the DAC, signal must stay within 0 to 511 | 290 |
| `--a1` `--p1` | amplitude (DAC steps) and period (samples) of sine 1 | 70, 64 |
| `--a2` `--p2` | same for sine 2 | 30, 8 |
| `--nom` | name of the result files `NAME.csv` and `NAME.png`, overwritten without warning | `fir617` |
| `-i` | then type other options without rebooting the board (give `--nom` on each line) | |

Each run takes 256 samples. The files are written next to the script (`ga144_fir.py` writes
`fir617.csv` and `fir617.png` in the current folder). Frequencies are relative to the sample
rate, which is set by the serial transmission. The first 7 output samples are the filling of
the filter.

Measured on the evaluation board (gain measured / theory) :

| filter | sines (period) | gain measured | theory |
|--------|----------------|---------------|--------|
| moving average | 64 / 8 | 0.976 / 0.001 | 0.975 / 0.000 |
| high pass | 64 / 8 | 0.048 / 0.000 | 0.048 / 0.000 |
| low pass 0.08 | 64 / 8 | 0.992 / 0.557 | 0.991 / 0.556 |
| low pass 0.15 | 32 / 4 | 0.978 / 0.192 | 0.978 / 0.192 |

The output of the GA144 differs from the same computation on the PC by less than one ADC
count. The DAC to ADC response is not linear (S curve), stay in the middle of the range.
A serial boot sometimes fails, the scripts boot again (up to 10 times).

## I2C bus

I2C master (about 80 kHz) on two GPIO pins, using two nodes : node 317 drives the clock,
node 217 drives the data and holds the protocol words.

### Wiring

| signal | node | chip pin | connector |
|--------|------|----------|-----------|
| SCL | 317.17 | 52 | J21.5 |
| SDA | 217.17 | 51 | J21.6 |

* one **4.7 kohm pull-up** from SCL to **1.8 V** and one from SDA to 1.8 V (a module may
  already have its own : check to which voltage they go)
* common ground between the module and the board
* **never 3.3 V or 5 V** on these pins : power the module with 1.8 V, or use a level shifter
  (PCA9306, TXS0102)
* J26 in

### Examples

| example (`examples/`) | what it does | output |
|---------|--------------|--------|
| `i2cscan.ga` | scan of the bus, every second | level of SCL and SDA, the addresses found, 999 |
| `i2cid.ga` | reads the id register 0xD0 of the device at 0x76 | 3 ACK flags (0 = ACK), the id, 999 |
| `i2ctemp.ga` | BMP280 temperature | degrees |
| `i2cpress.ga` | BMP280 temperature and pressure | degrees, hPa, altitude |

With a BMP280 module, `i2cscan` prints `1 1 118 999` (address 0x76) and `i2cid` prints
`0 0 0 88 999` (88 = BMP280). `0 0 999` means that the pull-ups are missing.

In VS Code : open the `.ga` file, **Compile**, then **Terminal**. From a terminal, after the
pre-compilation :

    python ga144_terminal.py COM12 examples/i2cscan_.ga
    python ga144_bmp280.py COM12 examples/i2cpress_.ga --count 5

Result of `i2cpress.ga` on the evaluation board :

    19.08 °C   1004.37 hPa   altitude 74 m (atmosphère standard)

The GA144 reads the calibration and the raw measure, the PC computes the formulas of the
datasheet (`ga144_bmp280.py`). The line `\ terminal: bmp280` of the program asks the
Terminal to show these values instead of the raw numbers. The altitude supposes 1013.25 hPa
at sea level : it changes with the weather, only differences over a short time are reliable.

`ga144_bmp280.py` boots again by itself when nothing arrives, the **Terminal** button does
not : click it again.

### Send or Terminal : the frame of `i2cpress.ga`

Both buttons load the same program, only the display differs. **Send** (`ga --port`) prints
the raw words received from the GA144, one per line. **Terminal** decodes them. Each frame
of `i2cpress.ga` is 39 words followed by 999 :

| words | content | example |
|-------|---------|---------|
| 1 to 3 | ACK flags, write of the configuration (0 = the sensor answers) | `0 0 0` |
| 4 to 6 | ACK flags, reading of the calibration | `0 0 0` |
| 7 to 30 | 24 calibration bytes (registers 0x88 to 0x9F), same in every frame | `123 111 ... 112 23` |
| 31 to 33 | ACK flags, reading of the measure | `0 0 0` |
| 34 to 36 | raw pressure (msb, lsb, xlsb) | `95 103 176` |
| 37 to 39 | raw temperature (msb, lsb, xlsb) | `126 131 128` |
| 40 | end of frame | `999` |

The raw values are not degrees nor hPa : they need the calibration bytes of this sensor.

### Write your own program

`i2cnodes.ga` is an include file (`include i2cnodes.ga`, not `require`). The application is
in node 216, which makes node 217 execute these words through their common port (see
`i2cid.ga`) :

| word of node 217 | stack | |
|------------------|-------|---|
| `i2c.start` | `( - )` | start or repeated start |
| `i2c.write` | `( byte - n )` | n = 0 : ACK, n = 1 : NACK |
| `i2c.read` | `( - byte )` | then `i2c.ack` or `i2c.nack` |
| `i2c.ack` | `( - )` | ask for one more byte |
| `i2c.nack` | `( - )` | last byte |
| `i2c.stop` | `( - )` | |

Addresses are 7 bits : send `address 2*` to write, `address 2* 1 +` to read (0x76 gives
0xEC and 0xED). Clock stretching by a device is not supported.

## I2S microphone INMP441

| module | node | chip pin | connector |
|--------|------|----------|-----------|
| SCK | 517.17 | 60 | J21.3 |
| WS | 417.17 | 59 | J21.4 |
| SD | 317.17 | 52 | J21.5 |
| VDD | **1.8 V** | | |
| GND and L/R | ground | | |

J21.5 is also the SCL pin of the I2C examples : disconnect the I2C device. Do not run the
programs when the microphone is not powered.

`i2snodes.ga` is an include file : node 417 is the master (about 15500 samples per second),
node 517 drives SCK, node 317 reads the 18 high bits of each sample and writes them to node
217.

| example (`examples/`) | what it does | PC side |
|---------|--------------|---------|
| `i2smic.ga` | level meter, one line every 4096 samples | **Terminal**, or `ga144_inmp441.py` |
| `i2srec.ga` | records 65536 samples (4 s) in the SRAM, then sends them | `ga144_wav.py` |
| `i2sfilt.ga` | same, with a 200 Hz high pass computed by the GA144 | `ga144_wav.py --brut` |
| `i2sled.ga` | the brightness of the LED on 500.17 follows the sound level | none (**Send**) |
| `spectre.ga` | 8 band spectrum analyzer, 125 Hz to 5.5 kHz | **Terminal**, or `ga144_spectre.py` |

The filter (`iirnodes.ga`) is made of two first order IIR sections, nodes 216 and 215, with
the ROM multiply `*.17` : `y = k (y + x - previous x)`. On a known test signal its output on
the board is identical to the same computation on the PC.

    python ga144_wav.py COM12 examples/i2sfilt_.ga --brut --normalise

Pre-compile (**Compile**), then :

    python ga144_inmp441.py COM12 examples/i2smic_.ga
    python ga144_wav.py COM12 examples/i2srec_.ga --normalise --coupe 200

Speak 5 to 10 cm from the microphone when `Parlez` is shown, the transfer then takes about
6 s and writes `micro.wav` (`-o` to change the name). The SRAM is 16 bits wide, the 16 high
bits of each sample are kept. `--normalise` amplifies to full scale, noise included.
`--coupe HZ` removes the low frequencies, where most of the background noise is (computed
on the PC).

### Spectrum analyzer

`spectre.ga` uses two nodes per band (two band pass sections, 16 nodes in parallel). The
levels are the same on the board as in the simulation of `source_python/gen_spectre.py`,
which writes the program.

    python ga144_spectre.py COM12 examples/spectre_.ga

## Audio : PCM5102A I2S DAC

En français : [documentation/audio_fr.md](documentation/audio_fr.md).

Play your own MP3 or WAV files from a GA144 kit, through a PCM5102A module : 46.875 kHz, mono or stereo.

| what you want | button (view *Send*) | compression | PC needed while it plays | longest sound |
|---|---|---|---|---|
| listen to a file of the PC now | **Stream audio** | yes (ADPCM 4 bit) | yes | no limit from the kit |
| put a song in the kit, which plays it alone | **Flash audio** | yes (ADPCM 4 bit) | only to write it | 5 min 35 stereo (tried), 11 min mono (computed), on a 16 MB flash |

You do not have to compress anything : choose an ordinary MP3 or WAV file, the PC compresses it and the chip
decompresses it.

### 1. Hardware

- A GA144 kit. **Stream audio** needs the external SRAM (never with the PSRAM). **Flash audio** needs an SPI
  flash larger than 1 MB (the sound is stored at 1 MB) ; tried with a 16 MB Winbond.
- A PCM5102A module and a TXS0108E level shifter.
- An FT232RL giving the 6 MHz sound clock.

Wiring diagram : [documentation/pcm5102a_cablage.pdf](documentation/pcm5102a_cablage.pdf)
(drawn by `python source_python/schema_pcm5102a.py`, needs matplotlib).

| GA144 | TXS0108E (1.8 V to 3.3 V) | PCM5102A module |
|-------|---------------------------|-----------------|
| pin 52 (317.17) | A1 -> B1 | BCK |
| pin 60 (517.17) | A2 -> B2 | DIN |
| pin 51 (217.17), 100 ohm in series | A3 -> B3 | LCK |

- **The module pins are SCK, BCK, DIN, LCK, GND, VIN** : DIN comes before LCK. Swapping them gives silence.
- The sample clock comes from outside : 6 MHz from the CBUS3 pin of an FT232RL (set to CLK6 with FT_PROG,
  VCCIO **1.8 V**) into pin 59 (417.17). BCK = 3 MHz, LCK = 46.875 kHz.
- Module : SCK solder jumper closed (the DAC makes its clock from BCK), H1L = L, H2L = L, H3L (XSMT) = H,
  H4L (FMT) = L. TXS0108E : VA and OE = 1.8 V, VB = 3.3 V (pin A3V3 of the module).
- The outputs are line outputs : headphones work, at a low level.
- **For Flash audio : a 1 kohm pull-up resistor between the flash CS# (pin 1) and 1.8 V.** Without it the
  player may not start again after a reset, and only a power cut helps (with it : 10 resets out of 10).

### 2. Software (once)

- The extension, Python, and : `python -m pip install numpy pyserial https://github.com/mschuldt/ga-tools/archive/refs/heads/master.zip`
- `ffmpeg`, for MP3 and other formats than WAV (`winget install Gyan.FFmpeg` on Windows, `sudo apt install ffmpeg`
  on Linux). Close and reopen VS Code afterwards.
- Choose the serial port of the kit : **Configuration Serial Port** (view *Config serial*).

Audio was tried on Windows.

### 3. Stream an audio file from the PC (mono or stereo)

1. Put jumper **J26 in**.
2. Click **Stream audio**, choose the file, then *Stereo* or *Mono*.
3. The sound starts after a few seconds. The task panel shows how full the buffer of the chip is.
4. To stop, close the task panel, or press another serial button (Send, Terminal, Test...).

### 4. Play from the SPI flash, without the PC

1. Put jumper **J26 in**.
2. Click **Flash audio**, choose the file, then *Stereo* or *Mono*, and confirm. **What the flash held is
   erased** (save it first with `ga144_flash.py <port> save` if you need it).
3. Wait for *Sound written*.
4. Put jumper **J26 out** and press reset : the song plays in a loop.

The kit then plays at each power-up, also from a USB charger (the FT232RL still gives the 6 MHz). To change
the song, do the same again.

### 5. If something does not work

| what happens | what to check |
|---|---|
| no sound at all | DIN and LCK swapped on the module (its pins are SCK, BCK, **DIN, LCK**) ; 6 MHz present on pin 59 |
| the chip does not answer, or writing fails | jumper J26 **in** ; the right serial port ; no other program holding it |
| nothing plays after **Flash audio** | jumper J26 **out**, then reset |
| plays once after writing, not after a reset | the 1 kohm pull-up on the flash CS# |
| the sound saturates | lower the level : `--peak -24` on the command line |
| error about `ffmpeg` | install it, then restart VS Code, or give a WAV file |
| Stream stops with *the chip does not answer* | press **Stream audio** again ; try *Mono* (it needs half the serial speed) |

### From a terminal

Run from the folder of the extension or of this repository (`python3` on Linux) :

```
python source_python/stream.py    COM14 file.mp3 [--stereo] [--start S] [--seconds S] [--peak DB]
python source_python/flashplay.py COM14 file.mp3 [--mono]   [--pcm] [--start S] [--seconds S] [--peak DB]
```

Without option, `stream.py` plays in **mono** and `flashplay.py` writes in **stereo**. `--start` and `--seconds`
take a part of the file. `--peak` is the level, -18 dBFS by default (a slight saturation was heard at -12).
`--pcm` stores 16 bit samples in the flash without compression (80 s stereo, 160 s mono, default -12).

A short clip can also be played from the SRAM, without compression, in a loop while the script runs :

```
python source_python/sramplay.py COM14 file.mp3 [--mono] [--start S] [--seconds S] [--peak DB] [--keep S]
```

11 s in stereo, 22 s in mono ; loading the whole SRAM takes about 70 s at 460800 baud (921600 gave wrong
sums with this script).

### How it works

- **ADPCM** stores on 4 bits the difference with the previous sample, with a step which follows the signal :
  four times less data than 16 bit samples. Here the step table has 8 words instead of the 89 of IMA ADPCM,
  so that it fits in a node (48.7 dB signal to noise on the test song, as IMA).
- **Decoder** in three nodes : 513 splits a word in 4 codes, 514 computes the step, 515 the sample (in stereo
  514 and 515 keep one state per channel).
- **Stream** (`stream.ga`) : node 708 receives, node 106 keeps the words in the SRAM (5.6 s in mono, 2.8 s in
  stereo) and gives them to the decoder ; after each block the chip tells the PC how full the buffer is.
  460800 baud in mono, 921600 in stereo.
- **Flash** (`flashadpcm.ga`) : node 705 reads the words from the flash, without the SRAM ; the player is at
  address 0, the sound at 1 MB, and the word 0xFFFF marks its end.
- The samples are moved to the sign bit (17) with `2* 2*` before node 517 drives the DAC.

Checked : the checksum of 196608 samples decoded in the chip, from the serial port and from the flash, equals
the model of the PC (`adpcm.py` ; `adpcmtest.py` compares the decoder alone). From the flash, 5 min 35 of a
song in stereo played to the end, clean, and started again. Streamed from the PC, a song of 7 min 06 played well
in stereo. The chip sometimes gives no answer to the first block of a stream (cause
unknown) : `stream.py` then boots it again, up to 3 times.

### Test programs

| program | what it does | state |
|---------|--------------|-------|
| `clk417.ga` (`source_python/clk417.py`) | measures the clock on 417.17 | 6.002 MHz (serial) |
| `i2sclk.ga` (`source_python/i2sclk.py`) | BCK and LCK only, measures LCK | 46.89 kHz (serial) |
| `i2ssine.ga` `i2ssine2m.ga` | sine, BCK 3 MHz (977 Hz) or 2 MHz (651 Hz), same script with the name | OK (user) |
| `sramplay.ga` (`source_python/sramplay.py`) | plays a clip stored in the SRAM | OK (user), mono and stereo |

## Flash : store a program in the SPI flash (start at power-up)

`Send` loads a program into the chip through the serial port, it is lost at the next reset.
`Flash` writes it into the SPI flash of the evaluation board (node 705): the GA144 then
starts it by itself at each reset and power-up.

### Flash memory reference

| board | flash memory | size | tested here |
|-------|--------------|------|-------------|
| kit version 1 | SST25WF080-75-4I-SAF | 8 Mbit (1 MB) | **yes**, all the flash tests |
| kit version 2 | Winbond W25Q128FWSIG | 128 Mbit (16 MB) | **yes**, on an EVB002: `id`, `save`, `restore` (144 KB) and a write test |
| kit2 (PSRAM test board) | ISSI IS25WP128 | 128 Mbit (16 MB) | `id`, `save`, a write test, a program flashed with **Flash** and **started from the flash** |

The flash memory can be replaced by the W25Q128FWSIG (the one of kit version 2). Reading it
was tried on an **EVB002** (`id` shows `0x6018`, `save` copied the 16 MB). Writing was tried
there too (2026-12-18): `restore` rewrote the first 144 KB (`0x24000` bytes: boot stream and
nucleus) of `polyforth_evb002.bin` and verified them, a different pattern written in a free
sector was read back exactly and erased again, and polyForth restarted normally from the
flash. With another board, check with `id`, `write` (it verifies what it wrote) and a start
with J26 OUT.

**polyForth backups of the flash** (`save`, in the root of the repository):

| File | Board | Flash | Content |
|---|---|---|---|
| `polyforth.bin` | homemade kit | **SST25WF080B** (1 MB) | the whole 1 MB (1 minute), polyForth written with arrayForth: boot stream at 0 (24 KB), nucleus at `0x20000` (10 KB) |
| `polyforth_evb002.bin` | EVB002 (Host chip) | **Winbond W25Q128FW** (16 MB) | the whole 16 MB, 15 minutes to read (about 18 KB/s): boot stream at 0, the same nucleus at `0x20000`, then the polyForth source text from `0x24000` to 5 046 272 (4.7 MB, it does not fit in the 1 MB of the kit); the rest is `0xFF` |

`restore polyforth.bin` puts polyForth back on the SST25WF080B kit (1 minute to read, about as long to write).
`write` refuses a `.bin` larger than 1 MB (it only takes boot streams): use `restore` for a
full image, from a terminal. A partial restore is possible: `restore` erases and writes only
the length of the file, so a file cut at `0x24000` bytes rewrites the boot stream and the
nucleus only. **Do not restore
`polyforth_evb002.bin` on another board** (other flash, other chip): it is a backup of that
EVB002. Do not restore a polyForth image on kit2 either: polyForth needs the external SRAM and drives nodes 007 and
008, where the PSRAM is wired. On the EVB002 the chip is about 5 % fast, which is why `ga144_flash.py` no longer
times its serial bits with a fixed loop but with the bit time measured by the ROM of node
708 (same method as **Send** and **Terminal**), so `id`, `dump` and `save` work on any board.

`ga144_flash.py` recognises the installed flash by its id and prints it (`flash:
SST25WF080B, id 0x1614, 1 MB`), then limits `save`, `restore` and `erase` to its size.
A boot stream must fit in 1 MB. With an unknown id it warns and assumes 1 MB.

Reading and writing are the same on both chips (from their datasheets):

| operation | instruction | SST25WF080B | W25Q128FW |
|-----------|-------------|-------------|-----------|
| read (also used at boot) | `03h` + 24-bit address | 30 MHz max | 50 MHz max |
| write enable | `06h` | same | same |
| page program | `02h` + address + 1 to 256 bytes | same | same |
| erase a 4 KB sector | `20h` + address | 40 ms typ., 150 max | 100 ms typ., 400 max |
| end of operation | `05h`, bit 0 (BUSY) | same | same |
| SPI modes | | 0 and 3 | 0 and 3 |

The difference is the write protection: the SST has one status register, the Winbond three.
`01h 00` clears only the first one, and the `CMP` bit of the second one *inverts* the
protection (the whole memory is protected when `CMP` = 1 and the first register is 0). It is
0 on a new chip. For the Winbond the script also sends `31h 00` before writing (used on a
real W25Q128FW, see above). The third register (`WPS`, factory 0) is not touched.

* SST25WF080-75-4I-SAF is the reference of the bill of materials of kit version 1. The tested
  chip identifies itself as an **SST25WF080B** (JEDEC id `62 16 14`, `id` shows `0x1614`).
* **Check the package before soldering**: the W25Q128FWSIG is an 8-pin SOIC **208 mil**, the
  SST25WF080B datasheet gives a SOIC **150 mil**. The Winbond is wider and may not fit the
  pads of a board designed for the narrow package.
* According to its datasheet, the W25Q128FWSIG has the id `EF 60 18` (`id` should show
  `0x6018`) and is marked `25Q128FWSG` on top.

### Requirements
* Python 3 with `pyserial` and `ga_tools` :
  `python -m pip install pyserial https://github.com/mschuldt/ga-tools/archive/refs/heads/master.zip`
* the serial port of the extension set to the programming port (USB port A of the board)

### From VS Code
As in arrayForth, two steps : **Stream** freezes the boot stream of a program that works,
**Flash** writes it.

1. open `foo.ga`, compile it (GA144 Compile, creates `foo_.ga`) and test it with `Send`
2. click **Stream** in the Send view : creates `foo_stream_.bin` (no board needed)
3. put jumper **J26 IN**
4. click **Flash** and confirm. It writes `foo_stream_.bin`. If there is no stream yet, or
   if `foo_.ga` is newer, it offers to generate it first
5. when "Flash written and verified" is shown, put **J26 OUT** and press reset
   (or power the board off and on)

**Flash file** (Send view, or `GA144 Flash File`) writes a `.bin` file chosen in a dialog : a
stream saved earlier, or a flash backup. No source file is needed.

**Warning:** writing erases the start of the flash. A program already stored there
(eForth, polyForth ...) is lost, save it first (see below).

| J26 | use |
|-----|-----|
| IN  | write the flash, and normal `Send` / `Terminal` |
| OUT | the program starts from the flash at reset / power-up |

### From a terminal

    python ga144_flash.py COM12 id                        # identify the flash
    python ga144_flash.py stream examples/foo_.ga         # make foo_stream_.bin (no port)
    python ga144_flash.py COM12 write examples/foo_stream_.bin   # write a stream, verify
    python ga144_flash.py COM12 write examples/foo_.ga    # both steps
    python ga144_flash.py COM12 write examples/foo_.ga --listen 5   # and print what node 708 sends
    python ga144_flash.py COM12 reset --listen 20         # reset and listen
    python ga144_flash.py COM12 dump 64                   # show the first bytes
    python ga144_flash.py COM12 save backup.bin           # copy the first 64 KB to a file
    python ga144_flash.py COM12 restore backup.bin        # write this file back

`save` copies 64 KB by default (`save backup.bin 1048576` for the whole 1 MB flash,
`16777216` for a 16 MB one, 15 minutes). `save` never overwrites an existing file.
J26 must be IN for all these commands, except `reset` which is used with J26 OUT (the same on the EVB002).
The program that starts from the flash keeps a fixed bit time: add `--timing P` to `write`,
`stream` and `reset --listen` for a chip that is not at its nominal speed (`--speed N` for another speed than 460800).
Replace `COM12` by your port (`/dev/ttyUSB0` on Linux).

Example : `examples/flashblink.ga`, the LED of node 500 flashes forever.

## Hardware : RTS modification for the start at power-up

On the USB port A of the board, the RTS signal drives the reset of the GA144. When RTS is
wired directly (or jumper J20 1-3 fitted on the EVB001 board), the chip can stay **held in
reset as long as no program opens the serial port** : the program in the flash does not
start after a power cut, but starts as soon as the port is opened.

* **board with the J20 jumper** : remove J20 1-3 (keep 2-4 : power-on circuit and reset
  button) to run without PC, put it back to program from the PC.
* **board with a soldered wire** : replace the wire by a **capacitor in series**. The steady
  level of RTS is blocked, but its changes still pass, so the PC can still reset the chip.

A **220 nF** series capacitor was tested successfully on a home board (start at power-up,
reset button, flash writing and reset from the PC). The protection parts below are
recommended, check their values on your board :

                                          1.8 V          1.8 V
                                            |              |
                                          10 k         Schottky diode
                                    (if no pull-up)    (cathode to 1.8 V)
                                            |              |
     USB A RTS ----||------[ 1 k ]----------+--------------+------ GA144 RESET-
                  220 nF                    |
                                  reset button / power-on circuit

* the tested board already had a pull-up resistor on the reset line, only the capacitor was
  added (no 1 k, no diode). Do not add the 10 k if your board has a pull-up.
* the GA144 works at **1.8 V** : when RTS rises, the capacitor can push the reset line
  above 1.8 V, the pull-up does not prevent it. A Schottky diode to 1.8 V (BAT54 for
  example) clamps this spike, the 1 k resistor limits the current in it. Recommended.
  Never connect the reset line to 3.3 V or 5 V.
* use a non polarised (ceramic) capacitor (220 nF works; if the PC does not reset the chip
  reliably, try a larger one, up to 1 uF).
* measure before soldering : voltage of the RTS wire in both states, and whether the reset
  line already has a pull-up to 1.8 V.

### Test the reset line

    python ga144_rts.py COM12

`0` / `1` set RTS off / on, `p` / `P` send a short / long pulse, `q` quits. Nothing is sent
to the chip. With a direct wire, `0` holds the chip in reset (the LED stops) and `1`
releases it. With the capacitor, a pulse `p` restarts the program.

After the modification, check : the program starts at power-up (J26 OUT, USB charger),
the reset button works, and `Flash` still works from the PC (J26 IN).

## eForth in the SPI flash

eForth (`btc:20110826 ga144:20110826`) starts from the flash and answers on a serial terminal, without any PC tool.

**The image of the homemade kit is not the image of the EVB002. Write the right file for your board.**

| File | Board | Content |
|---|---|---|
| `eforth_evb002.bin` | EVB002 (Winbond W25Q128FW) | first 64 KB of the flash, as read back from the board |
| `eforth_kit.bin` | homemade kit (SST25WF080B) | the same with zeros from 0x2400 to 0x26FF instead of `0xFF` (768 bytes) |

Why: the flash of `eforth_evb002.bin` is programmed up to 0x2400, but the boot stream goes on to 0x25CF. The boot ROM
reads `0xFF` there, the flash stays selected and drives pin 705.17 high at the next reset, so the ROM does not boot
from it. On the kit, `eforth_evb002.bin` started 5 times out of 36 resets; `eforth_kit.bin` started 40 times out of 40
(resets by the RTS line). The kit image has not been tried on the EVB002.

### Writing it (kit)

Fit J26, then:

```
python ga144_flash.py COM12 restore eforth_kit.bin
```

This erases what is at the beginning of the flash (polyForth or your program): save it first. Then remove J26.

### Terminal

eForth does not use node 708 but pins **100.17 (TX)** and **200.17 (RX)**, so it needs a second USB serial adapter:

- **1.8 V** signals only (3.3 V or 5 V on 200.17 can damage the GA144);
- 100.17 to RXD, 200.17 to TXD, common ground;
- same polarity as the port of node 708: TXD and RXD inverted (FT232R: set in the EEPROM with FT_PROG);
- 115200 baud, 8N1.

Reset the board, wait a second and type **one space**: eForth measures the speed on it and prints its banner and `ok`.

`examples/test_serie_100.ga` checks this wiring before eForth: started from the flash, it sends `100 OK` twice a second
and echoes the characters received between `<` and `>`.

### polyForth on the same wiring

polyForth also uses pins 100.17 and 200.17: the adapter and the settings above (115200 baud) are the same.

**Here too the kit has its own image**: `polyforth.bin` (1 MB, read back from the kit) for the homemade kit,
`polyforth_evb002.bin` (16 MB) for the EVB002.

Fit J26, write it, then remove J26:

```
python ga144_flash.py COM12 --speed 460800 restore polyforth.bin
```

Reset the board, wait a second and type one space. After some empty lines:

```
pF/G144.03b1 12/21/18
hi
1 2 + . 3 ok
```

On the kit, 40 resets out of 40 (RTS line) showed the banner. `polyforth.bin` needed no change: its boot stream is
complete.

## EVB002 : the Host and Target chips

The GreenArrays EVB002 board carries two GA144 chips. The **Host** is booted through USB
port A (for example COM8) and owns the 16 MB SPI flash, the SRAM and node 500, which drives
the reset of the **Target**. The Target has no flash: it is loaded through USB port C (COM10
in these tests, a second USB cable) or by the Host. The two chips are linked by two lines:

| Link | Nodes | Jumpers | Note |
|---|---|---|---|
| Synchronous (2 wires) | Host 300 to Target 300 | J34, J35 | the Host boots the Target; reset of the Target by Host node 500 through J22 pin 1 |
| SERDES | Host 701 to Target 001 | none (hard-wired) | the `up` port of both nodes |

What was verified on a real EVB002 (the first three lines need no extra cable, the others
need the cable of port C to read the Target):

| Test | Result |
|---|---|
| Port C (`ga144_test.py COM10`, `ga` with `--port COM10`) | the Target answers at 460800 and 921600 baud, at its nominal speed (the Host chip is about 5 % fast) |
| Host boots the Target over the synchronous link: `examples/target_sync.ga` | the Target prints 100 200 300 400 500 on COM10 |
| SERDES Host 701 to Target 001: `examples/target_serdes.ga` | 250001 pseudo-random words, 0 error (an altered sequence gives 131071) |
| SERDES Target 001 to Host 701: `target_serdes_rev.ga`, `target_serdes_rev2.ga` | 11 22 33 44, then 250001 words, 0 error |
| Throughput | the master loop reached about 25 million words per second (about 450 Mbit/s) without any sign of saturation; no error was proven above 14 million words per second (250 Mbit/s) |
| Boot of the Target through the SERDES, nothing sent over the synchronous link: `examples/target_serdes_boot.ga` | the Host resets the Target (node 500), then node 701 sends it a boot frame; the Target answers and the Host prints `111 11 22 33` on COM8 (3 runs out of 3) |
| Bigger Target program through the SERDES: `examples/target_big_host.ga` + `target_big_prog.ga`, frame made by `source_python/gen_serdes_boot.py` | the program of node 001 (35 words, up to 64) is assembled by ga-tools, stored in the RAM of Host node 601 and read by node 701 with port execution; the Host prints `111 1 4 9 ... 100 385` (3 runs out of 3) |
| SERDES buffer: `examples/serdes_buffer.ga` (the Target sends 150 words in one burst, Host node 701 pushes them into a delay line of nodes 702-704, node 705 checks them) | 150 words, 0 error at about 70 ns per word; at 8 turns of delay and below words are lost |
| Transparent port bridge of AB006: `examples/bridge.ga` (10 words) and `bridge_long.ga` (20000 words checked) | nodes 300 of both chips make Host node 400 and Target node 400 talk through their south port with flow control; 0 error, about 5 µs per word |
| Ganglia Mark 2 of AN017: `examples/ganglia.ga` (written by `source_python/gen_ganglia.py`) | a surface of 5 ganglion nodes (601-604, 502); node 701 sends 3 source-routed frames and prints the replies: read RAM of node 605 through 3 hops (333), read node 402 after a turn (222), write 777 then read back (777); 3 runs out of 3 |
| Ganglia through the bridge: `examples/ganglia_bridge.ga` (written by `source_python/gen_ganglia_pont.py`) | the Host sends source-routed frames through the bridge AB006 to ganglia on the Target chip and gets the replies back (222, 777); the bridge works in both directions |
| Delay line of AB005, a FIFO of 192 words in three nodes without code: `examples/delayline.ga` (Host only) | 250000 numbers come back 192 words later with 0 error (about 150 ns per word through the ring) |
| A program that really uses both chips: `examples/target_calcule.ga` | the Target computes the squares 1 to 100, the Host adds them and prints `111 1 4 9 16 25 36 49 64 81 100 385` on COM8 |

Run these programs with `ga144_target.py`. It builds the two-chip stream (`708-300`) of
`ga_tools`, boots the Host on the first port and reads the Target on the second one:

    python gaparser2 -dl Libraries -d examples -f target_sync.ga        # make target_sync_.ga
    python ga144_target.py COM8 COM10 examples/target_sync_.ga          # words of the Target
    python ga144_target.py COM8 COM10 examples/target_calcule_.ga --both --timing 0   # and of the Host

`--both` also prints what node 708 of the Host sends, `--reset-target` pulses RTS of the Target
port first (use it when the previous program left the Target in a bad state), a file with only
`chip host` boots just the Host (plain `708` stream), `--time` adds the arrival time of each
word, `--listen N` sets the listening time (10 s by default). Only RAM is written, never
the flash.

Things to know:

* The file must start with `chip host`: a comment before it makes `ga_tools` create a third,
  empty chip, and `ga` stops with "More than 2 chips". `ga --json` does not support two chips,
  hence the script.
* A Target program that ends without an endless loop is run again and again: finish it with
  `exit halt` and `: halt halt ;`.
* The Target is loaded by the Host, so nobody measures its bit time: its `708serial.ga` keeps
  the fixed one (`--timing P` lengthens it, 0 for this chip). The serial words of the Host
  node 708 in the examples are written out with a loop of 960 because the Host chip is
  about 6 % fast.
* The SERDES has no flow control. The sender must send its words in one burst (the first word
  is written to the `data` register, then `io` = `0x20000`, then the words to the `up` port),
  with a short delay after the first word and after the count. The receiver must store them in
  its RAM first (`@b !+`) and forward them afterwards: forwarding each word to the slow serial
  chain, or pausing between words, gives garbage (262142, the idle line). The RAM of a node
  holds 64 words, so about 10 values.
* To boot the Target through the SERDES (`target_serdes_boot.ga`): after a reset node 001 of the
  Target executes the words that arrive on the SERDES, like the ga-tools boot frames. Send a
  loader that copies the program to RAM, the program, then a call to it, and put the delay in the
  program, not in the stream (a Target that does not read loses words). The stack top must be
  0x3FFFE each time the Target fetches a word, so each word of the loader must leave the stack as
  it found it; end the program with an endless loop. The RTS line of USB port C resets the Target
  (RTS on = running, off = reset).
* The protocol is the one of the GreenArrays SERDES test of arrayForth (blocks 542 and 544 of
  `documentation/cf.html`): the first word of the master, `0x1201E`, is a call to a word of
  the slave.
* Jumper J26 (no boot) of the EVB002 is the same as on the kit: IN to use the flash bridge,
  OUT to start from the flash.

## Ganglia Mark 2 (AN017) : source-routed messages

Ganglia is a small routing protocol of GreenArrays (application note AN017,
`documentation/ganglia2_mark_a_dynamic_message_routing_surface.pdf`). A frame carries its own route: each
**ganglion** node reads the first words, forwards the rest to the next node, and the last ganglion hands the
**payload** (ordinary instructions) to a **data node** with no program of its own, which executes it by port
execution (AB004). The answer travels back along the same route. The code of the ganglion (cf block 2292) is
written in ga-tools in `source_python/gen_ganglia.py`, and the other `gen_ganglia_*.py` scripts write the examples
below. All of them were run on the Host chip of an EVB002 (Target through the bridge for two of them).

### Frame format

`[focus call] [call pump] [reply count - 1] [payload count - 1] [path words] [payload]`

* The **focus** is a `call` to the port of the source, so that the answer finds its way back.
* A **path word** is `(0x20000 if last) | n << 2 | direction` with E = 0, W = 1, N = 2, S = 3 (N is the
  increasing row). A segment (n, d) adds n ganglia, so a path has 1 + sum(n) ganglia. The direction of the **last**
  segment is the delivery direction: to deliver another way, end with a zero-length segment (`n = 0`).
* The payload for a read is `@p a!`, an address, then `@+ !p` (read one word and send it back).

### Running the examples

Pre-compile, then run on the Host (the programs print through nodes 702..707 and 708 of the Host, COM8):

    python ga144_target.py COM8 COM10 examples/ganglia_poll_.ga --both

Add `--reset-target` for the files that use the Target, `--time` to see when each word arrives. The `*_.ga` files
and the generators (`python source_python/gen_ganglia_croise2.py --hold 100000 > examples/ganglia_croise2.ga`)
are described in the header comment of each file.

| program | what it shows | result |
|---|---|---|
| `ganglia.ga` | 3 frames from node 701: 3 hops east (333), a turn east then south (222), write then read back (777) | `111 150 333 222 777`, 10 runs out of 10 |
| `ganglia_bridge.ga` | the same kind of frames from Host node 400 to ganglia on the **Target**, through the bridge AB006 (the answer comes back through it) | `111 222 777`, 10 runs out of 10 |
| `ganglia_croise.ga` | two paths that **cross** at node 502 (one going south, one going east), sent one after the other | `111 333 555` |
| `ganglia_croise2.ga` | the same with **two sources** (701 and 705), the frames really in flight together, crossing at 505; delay and hold parameters, and a control where the answer is never read | `111 333 555` for every delay (up to 3000 turns) and hold (up to 250000 turns) tried, only `111` for the control |
| `ganglia_multi.ga` | an answer of K words (1 to 38 tested) | exact |
| `ganglia_long.ga` | a long frame: the data words (40 in the file, 45 tested, i.e. a frame of 61 words) are made by a loop in the source, stored in the data node and read back | exact |
| `ganglia_croise3.ga` | a crossing on the **Target** chip: one path comes through the bridge, the other starts in a Target node; the frame of the Host waits, and is answered exactly when the Target frame releases the shared node | Host `111 222`, Target `888` |
| `ganglia_croise4.ga` | **three** paths that arrive at node 503 by three different ports | `111 333 222`, 5 runs out of 5 |
| `ganglia_croise4_conflit.ga` | the same node held for 0.9 s, two frames waiting together | `222 222` (wrong) |
| `ganglia_croise4_poll.ga` | the same, with the idle loop described below | `111 333 222`, 6 runs out of 6 |
| `ganglia_poll.ga` | `ganglia.ga` with the idle loop in every ganglion | `111 150 333 222 777`, 10 runs out of 10 |
| `relay_conflit.ga` | the same problem with the ROM `relay` chains | `238` (wrong) |

### What was learned

* **One frame in flight per source.** The first ganglion waits for the answer, and the answer needs the source to
  read: a source that writes a second frame meanwhile blocks. Several frames at once need several sources.
* **Several answer words.** Make the payload a loop on one instruction word (`@p push`, `@+ !p unext`). Several
  `@+ !p` words in a row block, because the answers come back while the source is still writing. A long frame is made by a loop
  in the source (node 701 has 64 words).
* **Crossing.** Paths cross a node on separate links. A link cannot carry two frames in opposite directions at the
  same time. A node has four links, so at most two frames cross it; the others wait for the busy ganglion.
* **The ROM `warm` is not safe when two frames wait together.** `warm` reads all the ports of the node at once.
  If two writers are already waiting when the node starts to listen, the word read is garbage (`222 222`) or the
  program stops. One frame at a time, or one frame waiting while one runs, is fine. The `relay` chains of the ROM
  have the same defect (`relay_conflit.ga`).
* **An idle loop that reads one port fixes Ganglia.** It reads `io`, looks at which neighbour is writing (bits 15, 13, 11, 9
  for the ports `right`, `down`, `left`, `up`) and jumps into that single port. `pump` has to drop the return address of
  the focus call so that the end of a frame comes back to the loop. It costs about 25 words, so each node only polls the
  neighbours that can send it a frame. The same loop cannot be used for `relay`: the ROM `relay` goes on executing
  from the port that fed it, so a node would serve only that port afterwards. Use a relay chain with one upstream
  neighbour only (as `relayled.ga` does).
* **Load order.** A source node that already runs makes the nodes loaded after it silent. Start every source with a
  long wait (`500 for 262143 for unext next`, about 0.3 s).
* **Good tests.** Run one frame alone before the pairs, add a control that must stay stuck, use `--time` and repeat
  the reference files ten times.

## External SRAM : test and speed

Tests made on homemade kits (SRAM ISSI IS61WV102416ALL, 1M x 16), driven by the SRAM cluster of `sram.ga`
(nodes 007, 008, 009) and `sram-minimal-master.ga` (node 107). Do not run the `psram*` programs on a board with
SRAM. The test programs and their scripts are in the extension from version 1.22.0
(folders `examples` and `source_python`).

On a new board, run the tests in this order (serial port of the kit, here COM12) :

| Test | Question | Good result |
|---|---|---|
| `sramtest.ga` (Terminal button) | does the SRAM answer, on all 16 pages ? | `0 0 4096` |
| `sramaddr.ga` | is every address line connected ? | `address lines OK` |
| `srammemtest.ga` | is every one of the 1048576 words good ? | `58 passes ... all passed` |
| `sram_speed.ga` | how fast is it ? | times, `wrong words read: 0` |

`srammemtest.ga` and `sram_speed.ga` must be pre-compiled with `gaparser2` first. The Python scripts need pyserial
and `ga_tools`.

```
python source_python/sram_addr.py COM12      # address lines
python source_python/srammemtest.py COM12    # whole SRAM, 57 patterns + a control, about 25 s
python source_python/sram_speed.py COM12     # speed
```

A serial boot sometimes fails (no answer, incomplete answer, `bad byte`) : run the test again before suspecting
the memory.

**`sramtest.ga`** writes 4096 words spread over the 16 pages and reads them back, with two complementary patterns.
The three numbers are the errors of the first pattern, the errors of the second one, and a control that compares
with a wrong pattern : it must count 4096, which proves that errors are detected. It is a quick test : **it can pass
with a faulty address line**.

**`sramaddr.ga`** writes one marker at address 0 and at each address having a single line high (a0 to a19, 21
words), in decreasing then increasing order, and reads them back. A line that is open or stuck makes two addresses
identical, and the script names the wrong markers. Line a(k) of the program is line A(k+2) of the address bus of
node 009 : look up this pin in the schematic of your board, as the SRAM pin names (A0, A1, ...) do not follow the
same numbering. Example seen on a new kit : a2 faulty, that is node 009 A04, GA144 pin 58, wired to SRAM pin 24.

**`srammemtest.ga`** uses the 13 fixed patterns and 44 pseudo random 16 bit sequences of
[teensy41_psram_memtest](https://github.com/PaulStoffregen/teensy41_psram_memtest), each written over the
1048576 words then read back, and a last negative control (the words read are compared with another sequence).
Result : **58 passes, all passed** (the control counts 131071, the counter is saturated). The first error
of a pass is reported with its page, address, value read and value expected. Data retention after a long wait is
not tested.

**`sram_speed.ga`** makes 1048576 writes then as many reads, timed by the PC. Same times on two kits, no wrong word.

### SRAM against PSRAM

Time of one access, and per 16 bit word (PSRAM measured on another board, see the next section) :

| Access | SRAM | PSRAM |
|---|---|---|
| write, 1 word | **0.12 us, 16.4 MB/s** | `psram!` 1.19 us, 1.7 MB/s |
| write, 8 words | | `psram8!` 3.56 us (0.45 us per word), 4.5 MB/s |
| write, 16 words | | `psram16!` 6.26 us (0.39 us per word), 5.1 MB/s |
| read, 1 word | **0.22 us, 9.0 MB/s** | `psram@` 1.88 us, 1.1 MB/s |
| read, 8 words | | `psram8@` 5.49 us (0.69 us per word), 2.9 MB/s |

The SRAM is about 9 to 10 times faster word by word, and about 3 times faster than the PSRAM bursts. The bursts
need consecutive words, aligned on a multiple of 8 or 16. The SRAM driver works word by word, without bursts.
These times are measured from the program : they include the loop (about 0.03 us) and the transfers between nodes.

## PSRAM APS6404L on kit2 (test)

**This is a test made on one hand-wired board ("kit2"), not a supported feature of the kit or of the extension.**

> **Warning: do not mount the SRAM.** The PSRAM is wired to pins of nodes **007** (data bus) and **008** (control
> lines), which are the nodes that drive the external SRAM of a GA144 board. On a board with its SRAM mounted, the two
> memories would fight on the same lines. Do not run these programs on such a board.

An APS6404L-SQH (64 Mbit = 8 MB, 1.8 V, quad SPI) used from the GA144 in QPI mode.
Schematic: [documentation/kit2/kit2_aps6404l.svg](documentation/kit2/kit2_aps6404l.svg) (labels in French).

### Wiring

| PSRAM | GA144 | Note |
|---|---|---|
| CE# | 008.1 | the pull-up of the board (R2, 5.1 kohm) is kept |
| SCLK | 008.3 | the pull-up R1 is removed, 47 ohm in series |
| SIO0, SIO1, SIO2, SIO3 | d00, d02, d05, d07 (bus of node 007) | |
| VDD (pin 8), VSS (pin 4) | 1.8 V, ground | 100 nF + 10 uF close to the chip |

Without the 10 uF, reads were wrong while the serial TX pin was driven. Without the 47 ohm resistor on SCLK, extra
clock pulses appeared with some data patterns (the programs also limit which bus lines switch).

### Words

The master is node **407** (`south b!`), with `require psram` and `include psramnodes.ga`. 16 bit words,
`a` = 16 bit address, `p` = page 0..63.

| Word | Stack | Time per access | Throughput |
|---|---|---|---|
| `psram!` | `( w a p - )` | 1.19 us | 1.7 MB/s |
| `psram@` | `( a p - w )` | 1.88 us | 1.1 MB/s |
| `psram8!` | `( w7 .. w0 a p - )` | 3.56 us, 8 words | 4.5 MB/s |
| `psram8@` | `( a p - w7 .. w0 )` | 5.49 us, 8 words | 2.9 MB/s |
| `psram16!` | `( r a p - )`, 16 words from RAM address `r` | 6.26 us, 16 words | 5.1 MB/s |

Nodes used by the memory: 006, 007, 008, 106, 107, 207, 307. CE# stays low less than the time of one access, so below
the 8 us limit of the data sheet (tCEM), but not below the 3 us of the extended temperature range.
`Libraries/psram.ga` is included in the extension from version 1.21.0.

### Tests

Pre-compile with `gaparser2`, then (serial port of the kit, here COM11):

```
python source_python/psrammemtest.py COM11          # 57 patterns + a control, 8 MB, about 5 minutes
python source_python/psram8m.py COM11 [psram8mb|psram16mb]   # quick test of the 8 MB
python source_python/psram_speed.py COM11 [psram_speedb]     # speed
```

`psrammemtest.ga` follows [teensy41_psram_memtest](https://github.com/PaulStoffregen/teensy41_psram_memtest) (the same
13 fixed patterns, 44 pseudo random 16 bit sequences). Result on kit2: all 58 passes passed. A few runs of
`psram8m.py` gave no answer, and one showed a wrong value of the negative control only, probably the serial link (not
proven).

Other examples: `psramtest.ga`, `psramburst.ga`, `psram16.ga` (words), and the first bring-up steps `psram_id.ga`,
`psram_spi.ga`, `psram_spiw.ga`, `psram_qrd.ga`, `psram_full.ga` + `psram_fullr.ga`, `psram_tx.ga` (effect of the
TX pin).

## Documentation of the examples (HTML)

Every example of `examples/`, every library of `Libraries/` and the GA144 ROM are explained in one page, with
the source code split by node and by word, the explanation next to each word, the address of each word, the
assembled 18-bit words (4 slots per word) and a map of the nodes used:

- in French : https://esaid.github.io/vscode-ga144/documentation/exemples/exemples.html
- in English : https://esaid.github.io/vscode-ga144/documentation/exemples/examples.html

Each page has a link to the other language. They are published by GitHub Pages from the branch `main`
(`documentation/exemples/` in the repository, not in the vsix; `.nojekyll` makes GitHub serve the files as they are),
so a push updates them after a minute or two; a local clone can also open them in a browser. Both pages are written by
`python source_python/gen_doc_exemples.py` (needs `ga_tools`; one compilation of each example for both languages)
from the explanations in `documentation/exemples/annotations/` (French) and `annotations_en/` (English, same keys).
It also writes `exemples.json`, all the compiled data, meant as the base of a future simulator.

## Tests and programs

State of the programs on the evaluation board. *user* : checked by eye or by hand on the kit,
*serial* : results checked through the serial port.

### Push button on 600.17 (pin 6)

Wiring : push button between **1.8 V** (never 3.3 V) and pin 6, the internal weak pulldown
holds the pin low (pressed = 1).

| program (`examples/`) | what it does | state |
|---------|--------------|-------|
| `bouton600.ga` | polling with a 30 ms filter, toggles the LED on 500.17 | OK (user) |
| `wakeup600.ga` | node 600 sleeps until the pin changes (`wake.press` `wake.release` of `gpio`), toggles the LED | OK (user) |

### LED and serial

| program | what it does | state |
|---------|--------------|-------|
| `blink500.ga` | blinks the LED | OK (user) |
| `ledcos.ga` | breathing LED (cos + PWM) | OK (user) |
| `candle.ga` | flickering candle (`rnd` + `pwm`) | OK (user) |
| `ledkey.ga` | a key toggles the LED, through `wire` nodes | OK (user) |
| `relayled.ga` `relayflash.ga` | routing with the ROM `relay`, N flashes | OK (user) |
| `echo708.ga` `echo18.ga` | echo of bytes and of 18-bit words | OK (serial) |
| `fibonacci.ga` `fibonacci_key.ga` | Fibonacci numbers, one per key | OK (serial) |

### Memory, flash, analog and links

| program | what it does | state |
|---------|--------------|-------|
| `sram-demo.ga` `sramtest.ga` | external SRAM, 4096 words | OK (serial) |
| `srammemtest.ga` `sram_speed.ga` | whole external SRAM (1M x 16), speed | OK (serial) |
| `spiflash.ga` | id and first bytes of the SPI flash | OK (serial) |
| `ga144_flash.py` | start from the flash, also at power-up | OK (user) |
| `adc617.ga` `adc_617.ga` | analog to digital converter | OK (serial) |
| `dac617.ga` | DAC looped back to the ADC | OK (serial) |
| `fir617_loop.ga` `fir617_ma8.ga` `fir617_param.ga` | FIR filters on node 617 | OK (serial) |
| `onewire517.ga` | 1-wire inside the chip | OK (serial), `ow.rcv` on an external wire not tested |
| `sync300.ga` `sync_pins.ga` | synchronous link | OK (serial), a few runs fail, cause unknown |

### I2C

| program | what it does | state |
|---------|--------------|-------|
| `i2cscan.ga` `i2cid.ga` | bus scan, id of the device | OK (serial), BMP280 at 0x76 |
| `i2ctemp.ga` `i2cpress.ga` | temperature and pressure of a BMP280 | OK (user) |

### I2S microphone

| program | what it does | state |
|---------|--------------|-------|
| `i2smic.ga` | level of the INMP441 | OK (user) |
| `i2srec.ga` | recording to a WAV file through the SRAM | OK (user) |
| `i2sfilt.ga` | recording with the filter in the GA144 | OK (user) |
| `i2sled.ga` | LED following the sound, also started from the flash | OK (user) |
| `spectre.ga` | 8 band spectrum analyzer | OK (user) |

### Comm ports

| program | what it does | state |
|---------|--------------|-------|
| `portpoll.ga` | reads the status bits of `io` to work while the neighbour is not writing | OK (serial) |
| `multiport.ga` | sleeps on two ports at once | OK (serial), wrong values with three ports, cause unknown |

### Delay, ROM maths and serial helpers

| program | what it does | state |
|---------|--------------|-------|
| `ledpulse.ga` `ledpulse2.ga` `ledpulse500.ga` | LED pulses with the `delay` and `gpio` libraries | OK (user) |
| `square_waves.ga` | square waves on a pin (nodes 517 and others) | not checked here |
| `fir708.ga` `interp708.ga` | RAM copies of the ROM words `taps` and `interp` in node 708 (`Libraries/rom.ga`) | OK (serial) |
| `test708serial.ga` `708serial.ga` `708serial-ASM.ga` `708recv.ga` `600serial.ga` | serial send and receive words included by the other programs (708 transmit, 708 receive, node 600 variant) | `708serial` and `708recv` OK (serial) |
| `flashblink.ga` | flash boot test, the LED on node 500 flashes | OK (user) |

### Include files (not run alone)

| file | used by |
|------|---------|
| `i2cnodes.ga` | `i2cscan.ga` `i2cid.ga` `i2ctemp.ga` `i2cpress.ga` |
| `i2snodes.ga` `iirnodes.ga` | `i2smic.ga` `i2srec.ga` `i2sfilt.ga` `i2sled.ga` `spectre.ga` |
| `sram.ga` `sram-minimal-master.ga` | `sram-demo.ga` `sramtest.ga` `srammemtest.ga` `sram_speed.ga` |
| `flashwriter.ga` | `ga144_flash.py` (flash writer and reader on node 705) |

### EVB002: Host and Target chips

These programs need the EVB002 board with its jumpers (see the section "EVB002 : the Host and Target chips").
Run them with `python ga144_target.py COM8 COM10 examples/<name>_.ga --both` after the pre-compilation
(`--reset-target` first if the previous run left the Target in a bad state; the file `target_big_host.ga` is a
template, see below). The results are printed by node 708 of the Host (COM8) or of the Target (COM10).

| program | what it does | state |
|---------|--------------|-------|
| `target_sync.ga` | the Host boots the Target over the synchronous link, the Target prints 100 200 300 400 500 | OK (serial) |
| `target_serdes.ga` | SERDES Host 701 to Target 001, 250001 words checked, with a timing marker | OK (serial) |
| `target_serdes_rev.ga` `target_serdes_rev2.ga` | SERDES Target 001 to Host 701, 4 words then 250001 words checked | OK (serial) |
| `target_calcule.ga` | the Target computes the squares 1 to 100, the Host adds and prints them (385) | OK (serial) |
| `target_serdes_boot.ga` | the Target is booted through the SERDES, nothing sent over the synchronous link (Host file alone) | OK (serial) |
| `target_big_host.ga` `target_big_prog.ga` | a bigger Target program (35 words) sent through the SERDES, kept in node 601 and read by port execution; `source_python/gen_serdes_boot.py` writes `target_big.ga` | OK (serial) |
| `delayline.ga` | delay line AB005: nodes 601, 600, 700 as a FIFO of 192 words (Host file alone) | OK (serial), 250000 words |
| `serdes_buffer.ga` | the delay line as a SERDES receive buffer, a burst of 150 words | OK (serial) |
| `bridge.ga` `bridge_long.ga` | transparent port bridge AB006: Host node 400 to Target node 400, 10 then 20000 words | OK (serial), about 5 µs per word |
| `ganglia.ga` | Ganglia Mark 2 (AN017): source-routed frames through ganglion nodes 601..604, 502 to nodes with no code (605, 402): read, turn, write | OK (serial), 3 runs out of 3 |
| `ganglia_bridge.ga` | Ganglia Mark 2 on the Target chip (400, 401, 501; data nodes 402, 502) driven by the Host through the AB006 bridge (Host 400 -> 300 -> pins -> Target 300 -> 400), replies come back the same way: read 502 after two turns (222), write then read 777 on 402 | OK (serial), 3 runs out of 3 |
| `ganglia_croise.ga` `ganglia_croise2.ga` `ganglia_croise3.ga` | two Ganglia paths that cross: one source, two sources (with a control), and on the Target chip with one path through the bridge | OK (serial) |
| `ganglia_multi.ga` `ganglia_long.ga` | an answer of K words, and a frame of 61 words made by a loop | OK (serial) |
| `ganglia_croise4.ga` `ganglia_croise4_conflit.ga` `ganglia_croise4_poll.ga` `ganglia_poll.ga` | three paths at one node: works, fails when two frames wait together, and works again with the idle loop that reads one port | OK (serial) |
| `relay_conflit.ga` | two `relay` packets waiting together at one node give a wrong value (same defect of `warm`) | shows the defect (serial) |

### ga-tools examples

| program | state |
|---------|-------|
| `port-execution.ga` `fast-ram-node.ga` `3-node-ram.ga` `3-node-ram-ASM.ga` | OK (serial) |
| `counter.ga` `715crystal.ga` | not tested (need an external crystal) |
| `racecar.ga` | not tested (needs a scope) |
| `variables.ga` | not tested (no output) |
| `hmm-sim.ga` | not tested (simulation only) |

A serial boot is sometimes silent or garbled : run the program again before looking for an
error in the code.

## Known Issues
* the Simulation view is not implemented
* a serial boot sometimes gives no output or garbled output, cause unknown : send again
add uppercase words
node number , number in yellow color , node number-number  
any number in yellow color --> fix it , now any number except a node in white color


## Building the extension

There is no build step for the JavaScript. What to do after a change :

| Changed | Rebuild |
|---|---|
| `source_python/gaparser2.py` or `source_python/bibliotheque_create.py` | `gaparser2.exe` and `gaparser2` |
| `source_python/ga.py` | `ga.exe` and `ga` |
| `ga144_*.py`, `launch_*.py`, `src/extension.js`, `package.json`, `Libraries/` | no binary, only repackage the `.vsix` |
| comments or code that never runs, in any of them | no binary |

The binaries are made with PyInstaller, each one on its own system (`.exe` on Windows, the
other one on Linux), from the `source_python/` folder (`python3` on Linux) :

    python -m PyInstaller --onefile --name gaparser2 gaparser2.py
    python -m PyInstaller --onefile --name ga --collect-all ga_tools --collect-submodules serial ga.py

Copy the result from `dist/` to `ga144_script/windows/` or `ga144_script/linux/`, then
package the extension with `npx @vscode/vsce package`.

## Credits and licences

The compilation to GA144 machine code is done by
[ga-tools](https://github.com/mschuldt/ga-tools) by Michael Schuldt, distributed under the
[GNU General Public License v3.0](https://www.gnu.org/licenses/gpl-3.0.html).

- The binaries `ga144_script/windows/ga.exe` and `ga144_script/linux/ga` contain ga-tools:
  they are covered by the GPL v3.0
  ([text](ga144_script/LICENSE-GPL-3.0.txt)). The source of ga-tools is at the link above, the
  frontend used to build them is `source_python/ga.py`.
- Several programs in `examples/` come from the ga-tools examples and keep that licence.
- The rest of the extension is under the MIT licence (`LICENSE.txt`).

## Release Notes

See [CHANGELOG.md](CHANGELOG.md).

### 1.27.0
Audio: **Stream audio** button in the view *Send*.

### 1.26.0
Audio: stereo streaming from the PC (`stream.py --stereo`), default level -18 dBFS.

### 1.25.0
Audio: the PC streams a file to the chip (`stream.py`, mono ADPCM).

### 1.24.0
Audio: a song written in the SPI flash is played in a loop without the PC (`flashplay.py`).

### 1.23.0
Audio: PCM5102A DAC, sine programs and playback of an audio file from the SRAM, with their scripts in the extension.

### 1.22.0
SRAM tests: address lines, whole memory and speed, with their scripts in the extension.

### 1.21.1
ISSI IS25WP128 flash recognised; clearer message for a full flash image.

### 1.21.0
`Libraries/psram.ga` and a memory test for a PSRAM wired on nodes 007 and 008 of a test board (the SRAM must not be
mounted); schematic.

### 1.20.0
Faster flash tool; eForth image for the homemade kit and polyForth checked on it; new Ganglia examples (crossing
paths, polling idle loop, relay hazard); HTML documentation of the examples in French and English.

### 1.19.1
Linux: the launcher scripts restore the exec bit of `ga144_script/linux/ga` and `gaparser2`.

### 1.19.0
EVB002 Host and Target: `ga144_target.py`, SERDES, delay line, bridge and Ganglia examples (see CHANGELOG).

### 1.18.2
**Flash** and **Stream** apply the chip timing (`myExtension.ChipTiming`) and the speed to the program;
`ga144_flash.py --speed N --timing P`. Checked on an EVB002 (+6) and on the kit (0).

### 1.18.1
**Flash**, `id`, `dump` and `save` work on any board (bit time measured by the ROM of node 708);
flash backups `polyforth.bin` and `polyforth_evb002.bin`; Windows serial port setup in the README.

### 1.18.0
**Send** and **Terminal** work on any board and at any speed: the serial words use the bit
time measured by the ROM of node 708 at boot. Programs are not modified.

### 1.17.1
**Send** uses the speed and the chip timing saved by **Test GA144**. Bytes left by the
previous program no longer spoil the next answer.

### 1.17.0
**Test GA144** asks for the speed (automatic or fixed) and saves it for **Send** and
**Terminal** (`myExtension.TerminalSpeed`, `myExtension.ChipTiming`).

### 1.16.3
**Configuration Serial Port** confirms the port only when it is really saved.

### 1.16.0 - 1.16.2
**Test GA144** button: checks the link PC to GA144, shows the FTDI driver settings and the
bytes received and expected.

### 1.15.2
`gaparser2`: library directory joined with `os.path.join`, binaries rebuilt.

### 1.15.1
README: Linux one-time setup.

### 1.15.0
Linux support: all commands (Pre-Compile, Compile, Send, Terminal, Stream, Flash) now work
on Linux. The Linux binaries have been rebuilt with PyInstaller / Python 3.12.

### 1.14.2
**Flash** recognises the installed flash memory (SST25WF080B or Winbond W25Q128FW, the
latter not tried on a board).

### 1.14.1
Comment toggling uses the Forth comments `\` and `( )`. Three examples that did not
work were removed.

### 1.14.0
8 band spectrum analyzer for the INMP441 microphone.

### 1.13.2
Examples `portpoll` and `multiport` : comm ports without blocking, and on two ports at once.

### 1.13.1
Example `i2sled` : the LED follows the sound level, also from the SPI flash.

### 1.13.0
INMP441 I2S microphone : level meter, recording to a WAV file, 200 Hz high pass computed
by the GA144.

### 1.12.0
I2C bus : master on nodes 317 and 217, scan and BMP280 examples (temperature, pressure),
decoded values in the Terminal.

### 1.10.0
Pin wakeup words in `gpio`, push button examples, FIR filter on the analog node 617, table of
the tests and programs.

### 1.9.0
Libraries made from the arrayForth ROM blocks (`rom`, `async`, `spi`, `analog`, `onewire`,
`sync`), new examples, `--words` option of the terminal.

## Working with Markdown

## video  tutorial 
<img width="353" height="148" alt="image" src="https://github.com/user-attachments/assets/5bb0394b-2db1-41ad-8b78-5046aff93305" />

tutorial extension GA144
download videos  : 

download_ga144...vsix.webm

install_vscode_extension.webm

example_compilation.webm

configuration_USB_programming.webm	




## For more information


**Enjoy!**
