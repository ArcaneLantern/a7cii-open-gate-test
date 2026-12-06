# A7C II 2.01: 4-Axis Anamorphic IBIS Roll Lock (`ibisroll_c2_v1`)

RAM-only coprocessor (`cpapp-b.bin`) modification disabling the Roll axis IBIS filter & reporting while preserving Pitch, Yaw, X, and Y stabilization (useful for mechanical gimbals where Roll axis IBIS fights gimbal motor Roll lock).

**Status:** `OFFLINE-EMULATED ONLY — NOT YET RUN ON PHYSICAL A7C II HARDWARE` (same mechanism verified on ZV-E1 and FX3).

## Sites (5 Thumb-2 words in `cpapp-b.bin` RAM, load base `0x108000`)

- `0xaba684` (`00285ed0` -> `002800bf`): `cmp r0, #0; beq #0xaba746` -> `cmp r0, #0; nop`, unconditionally executing the Roll IBIS reset block (`0xaba688..0xaba742`). Pitch, Yaw, X, and Y run untouched.
- `0xabb1ac` (`ac121288` -> `ac120022`): `ldrh r2, [r2]` -> `movs r2, #0` (Roll XY telemetry 1).
- `0xabb1b8` (`ac100088` -> `ac100020`): `ldrh r0, [r0]` -> `movs r0, #0` (Roll XY telemetry 2).
- `0xabb1c8` (`b0f90000` -> `4ff00000`): `ldrsh.w r0, [r0]` -> `mov.w r0, #0` (Roll angle getter 1).
- `0xabb1d4` (`ac10b0f9` -> `ac104ff0`): `ldrsh.w r0, [r0]` -> `mov.w r0, #0` (Roll angle getter 2).

Guarded by 7 bracketing byte sequences (`ram_guards`) and executed atomically via `WORDS_H` (`level 16` apply, `level 17` putback).

## Generator

```bash
python3 contrib/a7cii/ibisroll/gen_a7cii_ibisroll.py <path/to/cpapp-b.bin>
```

Writes `windows/tools/modding/designs/ibisroll_c2_v1.json` and `windows/tools/camera_tests/CT6_memory_read_check/helper/expected_words_ibisroll_c2_v1.h`.
