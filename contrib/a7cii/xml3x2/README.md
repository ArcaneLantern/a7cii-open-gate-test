# `xml3x2_c2_v1` — A7C II 2.01 Scoped 3:2 XML Sidecar & Long-GOP AVC Level Fix

> **Status: OFFLINE-EMULATED ONLY — NOT yet run on physical A7C II hardware.**
> The identical mechanism is hardware-proven on Sony ZV-E1 2.02 (`ArcaneLantern/zve1-open-gate-test#35`).

RAM-only `libmpr.so` polish step for open-gate recordings on the Sony A7C II (ILCE-7CM2, firmware 2.01).

## What It Fixes

With standard open-gate steps (`ogfile2560_hs_s_c2_v2`, `ogfile57r300m1_c2_v4`, `ogfile69r300m1_c2_v4`, beyond-5.7K), the MP4 container headers (`tkhd`, `stsd`, `PROF`) already report the true open-gate size, but two metadata outputs in `libmpr.so` still assumed stock 16:9:

1. **Sony NRT XML sidecar (`M01.XML` and embedded NRT metadata):** still wrote `pixel="3840" numOfVerticalLine="2160" aspectRatio="16:9"`, which causes Sony Catalyst Browse / Catalyst Prepare and gyro-stabilization tools to read a wrong aspect ratio.
2. **Long-GOP XAVC S `avcC` level (`CalcCodecLevel` at `0x21ee44`):** checked `height == 2160` (`b.eq`) instead of `height >= 2160` (`b.hs`), causing heights above `2160` (`2560`, `2880`, `3840`, `4096`, `4224`, `4288`) to fall back to H.264 Level `4.0`. With `b.hs`, `CalcCodecLevel` (`0x21ee44`) outputs **`L5.1` (`0x33`) at 24/25/30p**, **`L5.2` (`0x34`) at 50/60p**, and **`L6.0` (`0x3c`) at 100/120p** for `w >= 3840, h >= 2160` (while `av-cam.bin` encoder SPS declares `6.0`/`6.1` on 5.7K `ogfile57*`).

## How `xml3x2_c2_v1` Works (All 33MP Open-Gate Modes)

All writes live in `libmpr.so` RAM only (zero overlap with any `ogfile*` or `hevc25` patch):

- **Scoped 84-byte AArch64 cave at `0x6e260..0x6e2b4`** (inside 4 whole 24-byte `R_AARCH64_ABS64` records `0x6e260..0x6e2c0` in `.rela.dyn`), hooked by a single branch at `0x24f64c` in `NrtMetaWrapper::Init`:
  - Triggers **only** when stock `[x20,#0x5c..0x5e]` is `3840x2160` **and** live `g_videoParamComb[0]` (`0x2cdb0c`) has `height > 2160`.
  - Dynamically reads live `(width, height)` from `g_videoParamComb[0]`, so it accurately reports `3840x2560` (4K open gate), `5760x3840` (5.7K open gate), `6912x2880` (6.9K), and beyond-5.7K (`5760x4224`..`6528x4288`) — and clears `b_aspectValid = 0` so no bogus `aspectRatio="16:9"` attribute is written.
  - Leaves `1280x720`, `1920x1080`, `4096x2160`, `7680x4320`, and stock `3840x2160` 100% untouched.
  - Codec key validator (`0x24cb6c`) runs before the hook on stock `videoInfo` and succeeds; Gyroflow `<Device>` XML metadata is untouched.
- **Long-GOP AVC level fix (`CalcCodecLevel` at `0x21ee44`):** `b.eq` -> `b.hs` (`0x20040054` -> `0x22040054`) so for `w >= 3840, h >= 2160` (including heights `2560`, `2880`, `3840`, `4288`) `CalcCodecLevel` outputs **`L5.1` (`0x33`) at 24/25/30p**, **`L5.2` (`0x34`) at 50/60p**, and **`L6.0` (`0x3c`) at 100/120p** (while `av-cam.bin` encoder SPS declares `6.0`/`6.1` on 5.7K `ogfile57*`), leaving `<= 2160` (`1080p` L4.1/4.2, `720p` L4.0) untouched.
- **Firmware build guard:** `xml3x2_c2_v1` currently targets the `32014_05.2025101101` `libmpr.so` (`4fb6d886...`) and refuses with `0` writes on earlier `32014_05.2025092301` (`1da7cd62...`) via its read-only guards.
- **Safe commit / rollback order:** `level37` writes the cave first, AVC level second, and hook `0x24f64c` **last**. `level38` restores hook `0x24f64c` **first**, then AVC level and cave. `level36` is read-only.

## Usage

Apply standalone or combine with any open-gate state (`--xml3x2`):

```bash
python windows/tools/camera_tests/CT6_memory_read_check/open_gate_apply_c2.py --xml3x2-check
python windows/tools/camera_tests/CT6_memory_read_check/open_gate_apply_c2.py --xml3x2-only
python windows/tools/camera_tests/CT6_memory_read_check/open_gate_apply_c2.py --xml3x2-putback
python windows/tools/camera_tests/CT6_memory_read_check/open_gate_apply_c2.py --ntsc --xml3x2
```

Or use `macos/xml3x2_apply.command` / `macos/xml3x2_putback.command` (macOS), `windows/xml3x2_apply.cmd` / `windows/xml3x2_putback.cmd` (Windows), or `linux/xml3x2_apply.sh` / `linux/xml3x2_putback.sh` (Linux).

## Verification Status

### Offline Unicorn Emulation (7/7 suites PASS)
Recorded in `emulation_result_xml3x2.txt` (`build_xml3x2.py` against A7C II 2.01 `32014_05.2025101101` `libmpr.so` `4fb6d886...`; refuses with `0` writes on `32014_05.2025092301` `1da7cd62...`):
- `NrtMetaWrapper::Init` across 25 modes (`stock`, `3840x2560`, `5760x3840`, `6912x2880`, `6528x4288` x `720p`/`1080p`/`3840x2160`/`4096x2160`/`7680x4320`)
- `CalcCodecLevel` across 38 cases (`720p` L4.0, `1080p` L4.1/L4.2, and `w >= 3840, h >= 2160` across `2160`/`2560`/`2880`/`3840`/`4288` outputting `L5.1` (`0x33`) at 24/25/30p, `L5.2` (`0x34`) at 50/60p, and `L6.0` (`0x3c`) at 100/120p)
- Compiled helper ELFs (`level36` check, `level37` apply cave-first/hook-last, idempotency, `level38` putback hook-first bit-exact stock, 58/58 1-bit guard/site refusals with 0 writes, 16/16 write-failure rollbacks)

### Not Yet Hardware-Tested on A7C II
- This A7C II 2.01 port has **not** yet been run on a physical A7C II camera.
- The identical mechanism was hardware-proven on a PAL ZV-E1 2.02 (`ArcaneLantern/zve1-open-gate-test#35`): open-gate `3840x2560` wrote `<VideoLayout pixel="3840" numOfVerticalLine="2560"/>` (no bogus `16:9`, `<Device>` intact) + `avcC` L5.1, while stock `1080p` stayed `1920x1080 16:9` L4.1 untouched.
