# `ddxbase_a7cii_v1` — Sony A7C II (ILCE-7CM2) 2.01 Open-Gate Dead/Hot-Pixel Fix (Issue #12)

> **Status: Offline-emulated only — NOT YET RUN ON PHYSICAL A7C II HARDWARE.**
> The identical root cause and fix mechanism were hardware A/B proven on a Sony ZV-E1 (firmware 2.02) in `ArcaneLantern/zve1-open-gate-test#34` (reducing very bright hot pixels from 92 to 0 in open gate). This A7C II 2.01 port has passed full offline Unicorn ARM32 Thumb-2 + AArch64 ELF emulation against A7C II 2.01 `cpapp-b.bin` and `libsencore.so`, and is ready for community testing on physical A7C II hardware.

RAM-only fix for bright/hot pixels appearing in open-gate movie modes on the Sony A7C II (firmware 2.01, IMX554 33MP sensor). A cold boot (battery out for 10 seconds) or running putback restores stock.

## Root Cause

In A7C II 2.01 `cpapp-b.bin` (load base `0x108000`), `0x8dfb0e` loads the sensor defect-pixel (DDX) list for the active drive mode via `0x8df11c`:

1. For stock 16:9 full-frame movie modes (`0x08c0`/`0x28c0` NTSC 24p, `0x0880`/`0x2880` PAL 25p), the factory and user Backup DDX tables (`0x1871d28` / `0x1873e18`) store slice-local coordinates for the cropped 16:9 readout (`rect_h = 3958`, `y_off = 366`, `attr_flags & 2 == 0`).
2. In open gate, live sensor readout height increases to `4688` (`y_off = 0`). The defect loader `0x8df11c` detects that `runtime rect_h (4688) != Backup entry rect_h (3958)` and takes its mismatch path, interpreting those 16:9 slice-local coordinates as full-sensor coordinates — shifting the left half up by 366 rows and dropping/corrupting the right half, leaving uncorrected hot pixels across the frame.
3. Sony's own full-sensor `BASE` defect list (`drive_mode = 0x8000`, `hwid2 = (img5[4] & 0x60) | 0x10`, `attr_flags & 2 != 0`) already exists in the Backup tables and maps cleanly to full-sensor open-gate coordinates across both left and right readout slices, including both factory and user Pixel Mapping entries.

## How `ddxbase_a7cii_v1` Works

Atomic two-step RAM-only patch in `cpapp-b.bin` (compiled from `helper/readcheck.c` with 16-byte guards, pre-write checks, read-back verification, and automatic rollback):

1. **Step 1 (`ddxbase_cave_c2_v1`, level 16 apply / level 17 putback)**: writes 39 Thumb-2 words (`156` bytes) into the dead-zero `.text` tail at `0xc2ff40..0xc2ffdc`, bracketed by 16-byte zero guards at `0xc2ff30` and `0xc2ffdc`. Completely unreachable until Step 2 commits.
2. **Step 2 (`ddxbase_commit_c2_v1`, level 16 apply / level 17 putback)**: writes a single 4-byte-aligned word at `0x8dfc24` (`2b46fff7` -> `50f38cb9`, `b.w 0xc2ff40`), bracketed by 16-byte stock code guards at `0x8dfc14` and `0x8dfc28`.
   - Triggers **only** when `(drive_mode & ~0x2000)` is `0x08c0` or `0x0880`, defect correction is enabled, the matched Backup entry is not already BASE (`attr_flags & 2 == 0`), and `runtime rect_h > 3958` mismatches the Backup entry's `rect_h`.
   - Calls Sony's own `0x8dfd8a` for BASE (`0x8000`, preserving `flip_v`/`flip_h` bits 5..6, `hwid2 = 0x10`). If a valid BASE entry (`attr_flags & 2 != 0`) is found, passes it to `0x8df11c`; otherwise falls back cleanly to the original descriptor.
   - All stock 16:9 movie, Super 35 (`0x0821`), and still (`0xa000`) modes take the fast pass-through untouched (1 lookup only).
3. **Putback order**: restores the single commit word at `0x8dfc24` **first** (`level 17`, `ddxbase_commit_c2_v1`), then zeroes the cave (`level 17`, `ddxbase_cave_c2_v1`). A cold boot (battery out for 10 seconds) also restores stock.

## Usage

Include alongside any open-gate apply (4K, 5.7K, 6.9K, beyond-5.7K, NTSC or PAL):

```bash
python windows/tools/camera_tests/CT6_memory_read_check/open_gate_apply_c2.py --ddx-fix
```

Or apply / put back standalone (works on stock or on top of an already-applied open-gate state):

```bash
python windows/tools/camera_tests/CT6_memory_read_check/open_gate_apply_c2.py --ddx-fix-only
python windows/tools/camera_tests/CT6_memory_read_check/open_gate_apply_c2.py --ddx-fix-only --putback
```

Dedicated launchers are also provided:
- macOS: `macos/ddx_fix_apply.command` / `macos/ddx_fix_putback.command`
- Linux: `linux/ddx_fix_apply.sh` / `linux/ddx_fix_putback.sh`
- Windows: `windows/ddx_fix_apply.cmd` / `windows/ddx_fix_putback.cmd`
- Desktop GUI: tick **Open-gate dead/hot-pixel fix** or pick the standalone actions in `desktop/kit_options.json`.

## Verification Status

### Offline Unicorn Emulation (21/21 PASS)
Recorded in `emulation_result_ddxbase_a7cii.txt` (`emu_ddxbase_a7cii.py` + `build_ddxbase_a7cii.py`):
- **7/7 AArch64 Helper ELF checks**: level 16 cave apply (39 words, cave unreachable before commit), level 16 single-word commit at `0x8dfc24`, DMA-patched RAM bit-exact + passes live ARM32 Thumb-2 open-gate DDX, idempotency (0 writes on re-run), level 17 putback (commit first, cave second -> bit-exact stock), 104/104 guard & site flip refusals (0 writes), 8/8 readback-failure rollbacks restored bit-exact.
- **14/14 ARM32 Thumb-2 `cpapp-b.bin` checks**: stock 16:9 (`0x08c0`/`0x0880`/`0x28c0`/`0x2880`, `h=3958`) fast-DMA untouched (1 lookup), unpatched open gate (`h=4688`) reproduces exact Left shift + Right dropout bug, patched open gate (`h=4688`, all 4 modes, L+R, normal+flipped) 100% exact across factory + user pixels, factory-only BASE exact, missing-BASE fail-safe fallback, stock still (`0xa000`) & Super 35 (`0x0821`) untouched, globally disabled DDX untouched.

### Physical Hardware Testing
- **NOT YET TESTED on a physical Sony A7C II (2.01).**
- Identical root cause & fix mechanism hardware A/B verified on Sony ZV-E1 2.02 (`ArcaneLantern/zve1-open-gate-test#34`).
