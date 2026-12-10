# Card-speed check off for movie recording (ILCE-7CM2 (A7C II), firmware 2.01)

**Status: offline-emulated only — NOT yet run on physical A7C II 2.01 hardware.**
Port of the hardware-proven ZV-E1 (`ArcaneLantern/zve1-open-gate-test#32`, tested on PAL and NTSC with XAVC S-I 4K on a V60 card) and FX30 (`cardspeed_off_fx30_v1`) card-speed step; the design and binaries here are built from this firmware's own `libmpr.so`.

## What it does

`libmpr.so`'s `RateCheck::GetMediaTransferRateInh` compares the card's reported transfer rate with a threshold per card class (Class 10, V30, V60, V90, CFexpress VPG200 / VPG400) and, when the card is too slow for the movie setting, stores one "too slow" inhibit bit through its fourth argument. This step turns the two stores of those inhibit bits into NOPs, so the camera lets any card try any setting in its tables. A setting that is missing from the tables still stores `0x400` (two other stores, left untouched) and is still refused.

Memory only; a cold boot (battery out for 10 seconds) undoes it. Independent of the open-gate states. Use `cardspeed_apply` / `cardspeed_putback`, or `open_gate_apply_c2.py --cardspeed-only` / `open_gate_apply_c2.py --cardspeed-putback`, or the desktop window.

**Risk.** With the check off, a card that cannot keep up makes the recording stop and the clip can be lost. Use a card with nothing you need on it.

## Where

On the `2.01` `libmpr.so`:
- `RateCheck::GetMediaTransferRateInh`: `0x1056d0` (604 bytes), compare helper at `0x1056b0` (32 bytes), zero relocations in the 636-byte range.
- Two patched sites (`str w0, [x19]` `600200b9` -> NOP `1f2003d5`):
  - `0x105810` (inhibit marks `0x800` / `0x1000` — Class 10, V30)
  - `0x1058b0` (inhibit marks `0x2000` / `0x4000` / `0x8000` — V60, V90, CFexpress VPG200 / VPG400)
- Guard: the 64-byte ELF header and the full 636-byte range starting at `0x1056b0` are compared against the `2.01` file before any write; if anything differs, nothing is written.

## What was checked (offline)

- **Design (`build_cardspeed_c2.py`):** derives the design from the `2.01` `libmpr.so` and runs the firmware's own AArch64 code in Unicorn across all 6 card-class compare chains (Class 10, V30, V60, V90, VPG200, VPG400) plus the missing-from-tables `0x400` store: stock sets only its own inhibit bit below threshold, patched sets nothing at any rate, and `0x400` stays intact.
- **Compiled helper libraries (`level 18` check, `level 19` apply, `level 20` put back):** run in Unicorn against a simulated AArch64 camera process (`emu_cs_c2.py`, logged in `emulation_run.txt`): 28 checks, including all 628 non-site guard bytes and 64 ELF header bytes mutated one at a time (1,384 runs, all refused with zero writes), foreign instructions, failed / short / unseen writes (all rolled back), partial states, environment failures, and end-to-end semantic execution of the post-apply and post-putback in-memory `libmpr.so` code segment.

## Not yet verified

- Physical `A7C II 2.01` hardware run (offline-emulated only).
