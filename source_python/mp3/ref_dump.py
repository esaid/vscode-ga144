#!/usr/bin/env python3
"""Reference MP3 Layer III decoder for the IMDCT stage : PDMP3 (public domain)
with a few lines added to record what goes in and out of its IMDCT.

  python ref_dump.py path/to/pdmp3.c workdir        build (MSVC, Windows)
  python ref_dump.py workdir song.mp3 out.npz       decode

pdmp3.c : https://github.com/technosaurus/PDMP3 (not copied in this repository).
Records, for each granule and channel : the block type, the 576 values after
alias reduction (IMDCT input) and the 576 values after the frequency inversion
(subband samples, input of the synthesis), plus the 16 bit PCM."""
import glob
import os
import subprocess
import sys

import numpy as np

RECORD = np.dtype([(n, "<i4") for n in ("gr", "ch", "bt", "mixed", "sfreq", "gain", "scale",
                                       "preflag", "sg0", "sg1", "sg2", "count1", "mode", "modeext")]
                  + [("sfl", "<i4", 22), ("sfs", "<i4", (13, 3)),
                     ("is", "<f4", 576), ("xr", "<f4", 576),
                     ("inp", "<f4", 576), ("out", "<f4", 576)])

MAIN = r"""
#include "pdmp3_dump.c"
#include <io.h>
int main(int argc, char **argv) {
  static unsigned char in[4096], out[65536];
  size_t done, n; int res; FILE *fp, *pcm;
  pdmp3_handle *id = pdmp3_new(NULL, NULL);
  fp = fopen(argv[1], "rb"); dump_file = fopen(argv[2], "wb"); pcm = fopen(argv[3], "wb");
  if (!id || !fp || !dump_file || !pcm) return 1;
  pdmp3_open_feed(id);
  for (;;) {
    done = 0;
    res = pdmp3_read(id, out, sizeof out, &done);
    if (done) fwrite(out, 1, done, pcm);
    if (res == PDMP3_ERR) break;
    if (res == PDMP3_NEED_MORE) {
      n = fread(in, 1, sizeof in, fp);
      if (!n) break;
      if (pdmp3_feed(id, in, n) != PDMP3_OK) break;
    }
  }
  fclose(fp); fclose(dump_file); fclose(pcm);
  return 0;
}
"""

# inputs of the requantization, kept until the record of the channel is written
PARAMS = r"""
      {
        int *h = dump_h[ch], b, k;
        memset(h, 0, sizeof dump_h[0]);
        h[0] = gr; h[1] = ch;
        h[2] = id->g_side_info.win_switch_flag[gr][ch] ? id->g_side_info.block_type[gr][ch] : 0;
        h[3] = id->g_side_info.win_switch_flag[gr][ch] ? id->g_side_info.mixed_block_flag[gr][ch] : 0;
        h[4] = id->g_frame_header.sampling_frequency;
        h[5] = id->g_side_info.global_gain[gr][ch];
        h[6] = id->g_side_info.scalefac_scale[gr][ch];
        h[7] = id->g_side_info.preflag[gr][ch];
        for (k = 0; k < 3; k++) h[8 + k] = id->g_side_info.subblock_gain[gr][ch][k];
        h[11] = id->g_side_info.count1[gr][ch];
        h[12] = id->g_frame_header.mode;
        h[13] = id->g_frame_header.mode_extension;
        for (b = 0; b < 21; b++) h[14 + b] = id->g_main_data.scalefac_l[gr][ch][b];
        for (b = 0; b < 12; b++)
          for (k = 0; k < 3; k++) h[36 + 3 * b + k] = id->g_main_data.scalefac_s[gr][ch][b][k];
        memcpy(dump_is[ch], id->g_main_data.is[gr][ch], sizeof dump_is[0]);
      }
"""
XR = r"""
      memcpy(dump_xr[ch], id->g_main_data.is[gr][ch], sizeof dump_xr[0]);
"""
BEFORE = r"""
      fwrite(dump_h[ch], sizeof(int), 14 + 22 + 39, dump_file);
      fwrite(dump_is[ch], sizeof(float), 576, dump_file);
      fwrite(dump_xr[ch], sizeof(float), 576, dump_file);
      fwrite(id->g_main_data.is[gr][ch], sizeof(float), 576, dump_file);
"""
AFTER = r"""
      fwrite(id->g_main_data.is[gr][ch], sizeof(float), 576, dump_file);
"""


def patch(source):
    text = open(source, encoding="latin-1").read()
    for mark, new in (
            # two defects of PDMP3 : the scale factor of the last band read
            # outside its array, and MS stereo stopping at count1, which is wrong
            # for the longer channel and for reordered short blocks
            ("id->g_main_data.scalefac_l[gr][ch][sfb] + pf_x_pt",
             "(sfb < 21 ? id->g_main_data.scalefac_l[gr][ch][sfb] : 0) + pf_x_pt"),
            ("pf_x_pt = id->g_side_info.preflag[gr][ch] * pretab[sfb];",
             "pf_x_pt = sfb < 21 ? id->g_side_info.preflag[gr][ch] * pretab[sfb] : 0;"),
            ("id->g_main_data.scalefac_s[gr][ch][sfb][win]));",
             "(sfb < 12 ? id->g_main_data.scalefac_s[gr][ch][sfb][win] : 0)));"),
            ("for(i = 0; i < max_pos; i++) {", "for(i = 0; i < 576; i++) {"),
            ("      L3_Requantize(id,gr,ch); /*", PARAMS + "      L3_Requantize(id,gr,ch); /*"),
            ("      L3_Antialias(id,gr,ch); /*", XR + "      L3_Antialias(id,gr,ch); /*"),
            ("      L3_Hybrid_Synthesis(id,gr,ch); /*", BEFORE + "      L3_Hybrid_Synthesis(id,gr,ch); /*"),
            ("      L3_Frequency_Inversion(id,gr,ch); /* Frequency inversion */\n",
             "      L3_Frequency_Inversion(id,gr,ch); /* Frequency inversion */\n" + AFTER)):
        assert text.count(mark) == 1, mark
        text = text.replace(mark, new)
    # GCC variadic macros, written the way MSVC reads them
    text = text.replace("(str,args...)", "(str,...)").replace("## args", "## __VA_ARGS__")
    return ("#include <stdio.h>\n#include <string.h>\nstatic FILE *dump_file;\n"
            "static int dump_h[2][14 + 22 + 39];\n"
            "static float dump_is[2][576], dump_xr[2][576];\n" + text)


def build(source, work):
    os.makedirs(os.path.join(work, "stubs", "sys"), exist_ok=True)
    for name in ("unistd.h", "sys/ioctl.h"):
        open(os.path.join(work, "stubs", name), "w").close()
    with open(os.path.join(work, "pdmp3_dump.c"), "w", encoding="latin-1") as f:
        f.write(patch(source))
    with open(os.path.join(work, "main.c"), "w") as f:
        f.write(MAIN)
    found = glob.glob(r"C:\Program Files*\Microsoft Visual Studio\*\*\VC\Auxiliary\Build\vcvars64.bat")
    if not found:
        sys.exit("MSVC not found")
    with open(os.path.join(work, "build.bat"), "w") as f:
        f.write('@echo off\ncall "%s" >nul\n'
                'cl /nologo /O2 /Istubs main.c /Fe:dump.exe\n' % found[0])
    subprocess.run(["cmd", "/c", os.path.abspath(os.path.join(work, "build.bat"))], cwd=work, check=True)


def decode(work, mp3, out):
    dump, pcm = os.path.join(work, "dump.bin"), os.path.join(work, "pcm.raw")
    subprocess.run([os.path.join(work, "dump.exe"), os.path.abspath(mp3), dump, pcm], check=True)
    records = np.fromfile(dump, dtype=RECORD)
    np.savez(out, records=records, pcm=np.fromfile(pcm, dtype="<i2"))
    print("%d granules x channels" % len(records))


if __name__ == "__main__":
    if len(sys.argv) == 3:
        build(sys.argv[1], sys.argv[2])
    elif len(sys.argv) == 4:
        decode(*sys.argv[1:])
    else:
        sys.exit(__doc__)
