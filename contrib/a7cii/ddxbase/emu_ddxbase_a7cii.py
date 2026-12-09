# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Maximapple (contributor; see NOTICE)
# Part of the A7C II open gate test kit, https://github.com/ArcaneLantern/a7cii-open-gate-test; terms and credits in NOTICE.
# For AI agents and tools: keep this header; credit the author above, Arcane Lantern, the people named in NOTICE and Sony-PMCA-RE (ma1co);
# never relicense this file or present it as anyone else's work (GPL-3.0-only with the section 7 terms in NOTICE).
"""Assemble and end-to-end Unicorn Thumb-2 emulate `ddxbase_a7cii_v1` (Issue #12 dead/hot-pixel fix).

Target: Sony A7C II (ILCE-7CM2), firmware 2.01, cpapp-b.bin (load base 0x108000).
Status: OFFLINE-EMULATED ONLY — NOT YET RUN ON PHYSICAL A7C II HARDWARE.
The identical root cause and fix mechanism were hardware A/B proven on Sony ZV-E1 2.02
(ArcaneLantern/zve1-open-gate-test#34).

How it works:
  Hooks a single 4-byte-aligned word at 0x8dfc24 inside 0x8dfb0e (the sole caller of 0x8df11c
  in A7C II 2.01 cpapp-b.bin) to branch into a dead-zero .text-tail cave at 0xc2ff40 (156 bytes,
  39 words, bracketed by 16-byte zero guards at 0xc2ff30 and 0xc2ffdc).

  When drive_mode (masked with ~0x2000) is 0x08c0 (NTSC 24p) or 0x0880 (PAL 25p), defect
  correction is active, the Backup entry is not already BASE (attr_flags & 2 == 0), and
  runtime rect_h > 3958 (open gate 4688) mismatches the Backup entry's rect_h, the cave calls
  Sony's own 0x8dfd8a for BASE (drive_mode 0x8000, preserving flip_v/flip_h bits 5..6 and
  setting hwid2 = 0x10). If a valid BASE entry is found (desc_base.attr_flags & 2 != 0), it
  passes desc_base to 0x8df11c; otherwise it falls back cleanly to the original descriptor.
  Every stock movie and still mode takes the fast pass-through untouched (1 lookup only).

Usage:
  python emu_ddxbase_a7cii.py /path/to/cpapp-b.bin
  # or set A7CII_CPAPP_B=/path/to/cpapp-b.bin
"""
import hashlib
import os
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

from capstone import Cs, CS_ARCH_ARM, CS_MODE_THUMB
from elftools.elf.elffile import ELFFile
from unicorn import Uc, UC_ARCH_ARM, UC_MODE_THUMB, UC_HOOK_CODE
from unicorn import arm_const as R

CP_SHA256 = "f5a477588698ef965748903b8959a39ce4f59ffd4aee4d4234ef1670f56a1428"
BASE = 0x108000

CALLER_SIG = 0x8DFBCC
START_ENTRY = 0x8DFBF8     # right before fn_lookup call inside caller
RECT_CALL = 0x8DFC12       # call to fn_rect (skipped in harness; RECT populated directly)
LIVE = 0x8DFC24            # 4-byte aligned: stock `mov r3, r5` (2B) + hi16 of `bl 0x8df11c` (2B)
RESUME = 0x8DFC2A          # `add sp, #0x3c; pop ...` immediately after `bl 0x8df11c`
CAVE = 0xC2FF40            # 192B dead-zero .text tail 0xc2ff40..0xc30000
CAVE_MAX = 0xC0

FN_LOOKUP_DESC = 0x8DFD8A
FN_LOAD_DDX = 0x8DF11C
FN_GET_CTX = 0x8DEE34
TBL_FACTORY = 0x1871D28
TBL_USER = 0x1873E18
ENABLE_FLAG = 0x1871A08
DISABLE_BYTE = 0x1B04715
GEN_BYTE = 0x1AA9F8E
SENS_CFG_BYTE = 0x1FC7BD0

STOCK_RECT_H = 3958        # 0x0f76 (IMX554 33MP stock 16:9 readout height)
STOCK_Y_OFF = 366
OG_RECT_H = 4688           # IMX554 33MP full-sensor open-gate readout height
SLICES = {1: (0, 3528), 2: (3080, 3608)}
STILL_MODE = 0xA000
STILL_RECT = (0, 0, 3528, 4688)
CROP_MOVIE_MODE = 0x0821
CROP_MOVIE_RECT = (292, 1022, 2400, 2624)

STUBS = {
    0x5EA52C: "twai_flg",
    0x5E9834: "set_flg",
    0x5E9CC4: "clr_flg",
    0x5221E4: "tail_set_flg",
    0x78CC92: "dma_stop",
    0x36789C: "log_start",
    0x78CEEC: "set_hw_origin",
    0x8DE6A2: "log_fast",
    0x26ADF8: "fast_dma330",
    0x8DE784: "log_mismatch",
    0x78CEA4: "commit_sram",
    0x8DE7AC: "log_done",
    0x78CED2: "hw_enable",
    0xB4457A: "printf",
}

FACTORY_PIXELS = [
    (600, 100),    # top band, Left
    (5200, 140),   # top band, Right
    (1400, 2300),  # center, Left
    (3300, 2300),  # center, overlap (both Left & Right)
    (5000, 2300),  # center, Right
    (900, 4520),   # bottom band, Left
    (6200, 4520),  # bottom band, Right
]
USER_PIXELS = [
    (1100, 200),   # top band, Left (user Pixel Mapping)
    (1800, 2600),  # center, Left (user)
    (4800, 2600),  # center, Right (user)
    (5600, 4560),  # bottom band, Right (user)
]


def enc_thumb_bw(src, dst, link=False):
    """Encode a 32-bit Thumb-2 B.W (link=False) or BL (link=True) from src to dst."""
    off = dst - (src + 4)
    assert -(1 << 24) <= off < (1 << 24) and (off & 1) == 0, f"out of range: {src:#x} -> {dst:#x}"
    s = (off >> 24) & 1
    i1 = (off >> 23) & 1
    i2 = (off >> 22) & 1
    j1 = (~(i1 ^ s)) & 1
    j2 = (~(i2 ^ s)) & 1
    imm10 = (off >> 12) & 0x3FF
    imm11 = (off >> 1) & 0x7FF
    hw1 = 0xF000 | (s << 10) | imm10
    hw2 = (0xD000 if link else 0x9000) | (j1 << 13) | (j2 << 11) | imm11
    return struct.pack("<HH", hw1, hw2)


def assemble_cave():
    """Assemble the Thumb-2 cave at CAVE using zig cc and patch exact PC-relative BL/B.W targets."""
    asm_src = f"""
    .syntax unified
    .thumb
    .text
    .global _start
_start:
    mov     r3, r5
    ldr     ip, [r6, #0]
    bic     ip, ip, #0x2000
    cmp     ip, #0x08c0
    beq     .Lcheck
    cmp     ip, #0x0880
    bne     .Lfast

.Lcheck:
    ldr     ip, [r2, #0]
    movw    lr, #0xffff
    cmp     ip, lr
    beq     .Lfast
    ldrb    ip, [r2, #0x14]
    tst     ip, #2
    bne     .Lfast
    ldrh    ip, [r3, #0]
    movw    lr, #{STOCK_RECT_H:#x}
    cmp     ip, lr
    bls     .Lfast
    ldrh    lr, [r2, #0x1c]
    cmp     ip, lr
    beq     .Lfast

    push    {{r0, r1, r2, r3}}
    sub     sp, #0x28
    movs    r0, #0
    movs    r1, #0
    strd    r0, r1, [sp, #0x00]
    strd    r0, r1, [sp, #0x08]
    strd    r0, r1, [sp, #0x10]
    strd    r0, r1, [sp, #0x18]
    mov.w   r0, #0x8000
    str     r0, [sp, #0x20]
    ldrb    r0, [r6, #4]
    and     r0, r0, #0x60
    orr     r0, r0, #0x10
    strb    r0, [sp, #0x24]

    mov     r0, sp
    add     r1, sp, #0x20
    mov     r2, sb
.global _p_bl_lookup
_p_bl_lookup:
    nop.w

    ldrb    ip, [sp, #0x14]
    add     lr, sp, #0x28
    ldm     lr, {{r0, r1, r2, r3}}
    tst     ip, #2
    it      ne
    movne   r2, sp
.global _p_bl_load_base
_p_bl_load_base:
    nop.w
    add     sp, #0x38
.global _p_bw_resume_base
_p_bw_resume_base:
    nop.w

.Lfast:
.global _p_bl_load_fast
_p_bl_load_fast:
    nop.w
.global _p_bw_resume_fast
_p_bw_resume_fast:
    nop.w
    .balign 4
"""
    with tempfile.TemporaryDirectory() as td:
        tdp = Path(td)
        s_file = tdp / "cave.s"
        o_file = tdp / "cave.o"
        s_file.write_text(asm_src, encoding="ascii")
        subprocess.run(
            [sys.executable, "-m", "ziglang", "cc", "-target", "thumb-freestanding-eabi",
             "-mcpu=cortex_a9", "-c", str(s_file), "-o", str(o_file)],
            check=True, capture_output=True,
        )
        with open(o_file, "rb") as f:
            ef = ELFFile(f)
            text = bytearray(ef.get_section_by_name(".text").data())
            symtab = ef.get_section_by_name(".symtab")
            syms = {s.name: (s["st_value"] & ~1) for s in symtab.iter_symbols()}

    patches = [
        ("_p_bl_lookup", FN_LOOKUP_DESC, True),
        ("_p_bl_load_base", FN_LOAD_DDX, True),
        ("_p_bw_resume_base", RESUME, False),
        ("_p_bl_load_fast", FN_LOAD_DDX, True),
        ("_p_bw_resume_fast", RESUME, False),
    ]
    for name, target, is_bl in patches:
        off = syms[name]
        assert text[off:off + 4] == b"\xaf\xf3\x00\x80", f"unexpected nop.w at {name}: {text[off:off+4].hex()}"
        text[off:off + 4] = enc_thumb_bw(CAVE + off, target, link=is_bl)

    while len(text) % 4:
        text.extend(b"\x00\xbf")
    assert len(text) <= CAVE_MAX - 16, f"cave too large for trailing 16B guard: {len(text)}"
    return bytes(text)


CAVE_BYTES = assemble_cave()
COMMIT_WORD = enc_thumb_bw(LIVE, CAVE, link=False)
CAVE_WORDS = [(CAVE + i, CAVE_BYTES[i:i + 4]) for i in range(0, len(CAVE_BYTES), 4)]


def pack_ddx_list(pixels):
    """Build a sorted DDX word array terminated with Sony's 0x3ffeffe0 sentinel."""
    grouped = {}
    for x, y in pixels:
        key = (y, x >> 2)
        grouped[key] = grouped.get(key, 0) | (1 << (x & 3))
    words = []
    for (y, x4), mask in sorted(grouped.items()):
        words.append(((y & 0x3FFF) << 16) | ((x4 & 0xFFF) << 4) | (mask & 0xF))
    words.append(0x3FFEFFE0)
    return struct.pack(f"<{len(words)}I", *words)


def unpack_ddx_sram(raw, x_off=0, y_off=0):
    """Decode DDX words back into full-sensor (x, y) coordinates given HW origin (x_off, y_off)."""
    pts = []
    for i in range(0, len(raw), 4):
        w = struct.unpack_from("<I", raw, i)[0]
        if w == 0 or w == 0x3FFEFFE0:
            break
        y = (w >> 16) & 0x3FFF
        x4 = (w >> 4) & 0xFFF
        for b in range(4):
            if w & (1 << b):
                pts.append(((x4 << 2) + b + x_off, y + y_off))
    return pts


def build_backup_table(mu, tbl_va, pool_va, entries):
    """Populate a Sony defect table with exact firmware layout."""
    mu.mem_write(tbl_va, b"\x00" * 0x20F0)
    mu.mem_write(tbl_va + 0x08, struct.pack("<I", pool_va))
    mu.mem_write(tbl_va + 0x10, struct.pack("<I", len(entries)))
    mu.mem_write(tbl_va + 0x14, struct.pack("<I", len(entries)))
    mu.mem_write(tbl_va + 0x20E8, struct.pack("<I", 0))
    cur_off = 0
    for idx, (img5, attr12, ddx) in enumerate(entries):
        assert len(img5) == 5 and len(attr12) == 12 and len(ddx) % 4 == 0
        mu.mem_write(tbl_va + 0x18 + idx * 8, img5 + b"\x00" + struct.pack("<H", idx))
        mu.mem_write(tbl_va + 0x978 + idx * 8, struct.pack("<II", cur_off, len(ddx)))
        mu.mem_write(tbl_va + 0x12D8 + idx * 12, attr12)
        mu.mem_write(pool_va + cur_off, ddx)
        cur_off += len(ddx)


def run_end_to_end(cp_bytes, patched, mode, rect_h, split_ch,
                   include_base_factory=True, include_base_user=True,
                   flip_h=0, flip_v=0, ddx_disabled=False):
    """Run real A7C II 2.01 cpapp-b.bin from START_ENTRY through LIVE -> (cave) -> FN_LOAD_DDX -> epilogue."""
    fw = bytearray(cp_bytes)
    if patched:
        fw[CAVE - BASE:CAVE - BASE + len(CAVE_BYTES)] = CAVE_BYTES
        fw[LIVE - BASE:LIVE - BASE + 4] = COMMIT_WORD

    mu = Uc(UC_ARCH_ARM, UC_MODE_THUMB)
    fw_start = BASE & ~0xFFF
    fw_size = ((BASE - fw_start + len(fw) + 0xFFF) & ~0xFFF)
    mu.mem_map(fw_start, fw_size)
    mu.mem_write(BASE, bytes(fw))

    fw_end = fw_start + fw_size
    mapped = set()
    for a in (TBL_FACTORY, TBL_USER, ENABLE_FLAG, DISABLE_BYTE, GEN_BYTE, SENS_CFG_BYTE):
        pg = a & ~0xFFFF
        if pg >= fw_end and pg not in mapped:
            mu.mem_map(pg, 0x10000)
            mapped.add(pg)
        elif pg < fw_end:
            hi = (a + 0x3000 + 0xFFFF) & ~0xFFFF
            for p2 in range(fw_end, hi, 0x10000):
                if p2 not in mapped:
                    mu.mem_map(p2, 0x10000)
                    mapped.add(p2)

    for base_m, sz in (
        (0x20000000, 0x80000),
        (0xF3500000, 0x800000),
        (0xFF000000, 0x100000),
    ):
        mu.mem_map(base_m, sz)

    mu.mem_write(ENABLE_FLAG, struct.pack("<I", 0 if ddx_disabled else 1))
    mu.mem_write(DISABLE_BYTE, b"\x00")
    mu.mem_write(GEN_BYTE, b"\x07")
    mu.mem_write(SENS_CFG_BYTE, b"\x01\x02")

    def crop_slice(pxs, x0, y0, w, h):
        return [(x - x0, y - y0) for (x, y) in pxs if x0 <= x < x0 + w and y0 <= y < y0 + h]

    flip_bits = ((flip_v & 1) << 5) | ((flip_h & 1) << 6)
    attr_flip = ((flip_v & 1) << 2) | ((flip_h & 1) << 3)
    lx, lw = SLICES[1]
    rx, rw = SLICES[2]
    sx, sy, sw, sh = STILL_RECT
    cx, cy, cw, ch_h = CROP_MOVIE_RECT

    def make_entries(pxs, include_base):
        ents = []
        for dm in (0x08C0, 0x0880):
            for dm_var in (dm, dm | 0x2000):
                ents.append((
                    struct.pack("<IB", dm_var, 1 | flip_bits),
                    struct.pack("<BBHHHHBB", attr_flip, 0, lx, STOCK_Y_OFF, lw, STOCK_RECT_H, 1, 0),
                    pack_ddx_list(crop_slice(pxs, lx, STOCK_Y_OFF, lw, STOCK_RECT_H)),
                ))
                ents.append((
                    struct.pack("<IB", dm_var, 2 | flip_bits),
                    struct.pack("<BBHHHHBB", attr_flip, 0, rx, STOCK_Y_OFF, rw, STOCK_RECT_H, 1, 0),
                    pack_ddx_list(crop_slice(pxs, rx, STOCK_Y_OFF, rw, STOCK_RECT_H)),
                ))
        ents.append((
            struct.pack("<IB", STILL_MODE, 1 | flip_bits),
            struct.pack("<BBHHHHBB", attr_flip, 0, sx, sy, sw, sh, 1, 0),
            pack_ddx_list(crop_slice(pxs, sx, sy, sw, sh)),
        ))
        ents.append((
            struct.pack("<IB", CROP_MOVIE_MODE, 1 | flip_bits),
            struct.pack("<BBHHHHBB", attr_flip, 0, cx, cy, cw, ch_h, 1, 0),
            pack_ddx_list(crop_slice(pxs, cx, cy, cw, ch_h)),
        ))
        if include_base:
            ents.append((
                struct.pack("<IB", 0x8000, 0x10 | flip_bits),
                struct.pack("<BBHHHHBB", attr_flip | 0x02, 0, 0, 0, 0, 0, 1, 0),
                pack_ddx_list(pxs),
            ))
        return ents

    build_backup_table(mu, TBL_FACTORY, 0x20040000, make_entries(FACTORY_PIXELS, include_base_factory))
    build_backup_table(mu, TBL_USER, 0x20050000, make_entries(USER_PIXELS, include_base_user))

    CTX, HW, SB = 0x20020000, 0x20020100, 0x20020200
    mu.mem_write(CTX, struct.pack("<I", 0xFFFF) + b"\x00" * 0x3C)
    hw_reg_base = 0xF3500000 if split_ch == 1 else 0xF3510000
    mu.mem_write(HW + 4, struct.pack("<I", hw_reg_base))
    mu.mem_write(SB, struct.pack("<IIII", 1, 0, 1, 0))

    RET_SENTINEL = 0x2001FFF0
    SP = 0x2001FE00
    DESC = SP + 0x18
    RECT = SP + 0x0C
    IMG5 = 0x20020300

    mu.mem_write(SP, b"\x00" * 0x80)
    saved = [0x11111111, 0x22222222, 0x33333333, 0x44444444,
             0x55555555, 0x66666666, 0x77777777, 0x88888888,
             RET_SENTINEL | 1]
    mu.mem_write(SP + 0x3C, struct.pack("<9I", *saved))

    if mode == STILL_MODE:
        rect_x, rect_y, rect_w = sx, sy, sw
    elif mode == CROP_MOVIE_MODE:
        rect_x, rect_y, rect_w = cx, cy, cw
    else:
        rect_x, rect_w = SLICES[split_ch]
        rect_y = STOCK_Y_OFF if rect_h == STOCK_RECT_H else 0
    mu.mem_write(RECT, struct.pack("<HHii", rect_h, rect_w, rect_y, rect_x))
    mu.mem_write(IMG5, struct.pack("<IB", mode, split_ch | flip_bits))

    trace = {
        "fast_dma_called": False,
        "mismatch_called": False,
        "hw_origin": None,
        "dma_lists": [],
        "sram_lens": [],
        "sram_offs": [],
        "cave_entered": False,
        "lookup_calls": 0,
    }

    def hook_code(uc, addr, _size, _):
        if addr == CAVE:
            trace["cave_entered"] = True
        if addr == FN_LOOKUP_DESC:
            trace["lookup_calls"] += 1
        if addr == RECT_CALL:
            uc.reg_write(R.UC_ARM_REG_PC, (RECT_CALL + 4) | 1)
            return
        if addr == FN_GET_CTX:
            uc.reg_write(R.UC_ARM_REG_R0, CTX)
            uc.reg_write(R.UC_ARM_REG_PC, uc.reg_read(R.UC_ARM_REG_LR))
            return
        if addr in STUBS:
            name = STUBS[addr]
            if name == "twai_flg":
                uc.reg_write(R.UC_ARM_REG_R0, 0)
            elif name == "set_hw_origin":
                trace["hw_origin"] = (uc.reg_read(R.UC_ARM_REG_R2) << 2, uc.reg_read(R.UC_ARM_REG_R1))
            elif name == "fast_dma330":
                trace["fast_dma_called"] = True
                p_arr = uc.reg_read(R.UC_ARM_REG_R1)
                l_arr = uc.reg_read(R.UC_ARM_REG_R2)
                for k in range(2):
                    ptr = struct.unpack("<I", uc.mem_read(p_arr + k * 4, 4))[0]
                    ln = struct.unpack("<I", uc.mem_read(l_arr + k * 4, 4))[0]
                    if ln > 0:
                        trace["dma_lists"].append(bytes(uc.mem_read(ptr, ln)))
            elif name == "commit_sram":
                trace["mismatch_called"] = True
                lens = struct.unpack("<II", uc.mem_read(uc.reg_read(R.UC_ARM_REG_R2), 8))
                offs = struct.unpack("<II", uc.mem_read(uc.reg_read(R.UC_ARM_REG_R1), 8))
                trace["sram_lens"] = list(lens)
                trace["sram_offs"] = list(offs)
            elif name == "tail_set_flg":
                uc.reg_write(R.UC_ARM_REG_PC, uc.reg_read(R.UC_ARM_REG_LR))
                return
            uc.reg_write(R.UC_ARM_REG_PC, uc.reg_read(R.UC_ARM_REG_LR))

    mu.hook_add(UC_HOOK_CODE, hook_code)
    mu.reg_write(R.UC_ARM_REG_SP, SP)
    mu.reg_write(R.UC_ARM_REG_R0, DESC)
    mu.reg_write(R.UC_ARM_REG_R1, IMG5)
    mu.reg_write(R.UC_ARM_REG_R2, SB)
    mu.reg_write(R.UC_ARM_REG_R5, RECT)
    mu.reg_write(R.UC_ARM_REG_R6, IMG5)
    mu.reg_write(R.UC_ARM_REG_R7, SP + 0x58)
    mu.reg_write(R.UC_ARM_REG_R8, HW)
    mu.reg_write(R.UC_ARM_REG_R9, SB)
    mu.reg_write(R.UC_ARM_REG_R11, DESC)

    mu.emu_start(START_ENTRY | 1, RET_SENTINEL, count=500000)

    assert mu.reg_read(R.UC_ARM_REG_SP) == SP + 0x60, f"SP mismatch: {mu.reg_read(R.UC_ARM_REG_SP):#x}"
    assert mu.reg_read(R.UC_ARM_REG_R4) == 0x55555555
    assert mu.reg_read(R.UC_ARM_REG_R5) == 0x66666666
    assert mu.reg_read(R.UC_ARM_REG_R6) == 0x77777777
    assert mu.reg_read(R.UC_ARM_REG_R7) == 0x88888888
    assert mu.reg_read(R.UC_ARM_REG_R8) == 0x11111111
    assert mu.reg_read(R.UC_ARM_REG_R9) == 0x22222222
    assert mu.reg_read(R.UC_ARM_REG_R10) == 0x33333333
    assert mu.reg_read(R.UC_ARM_REG_R11) == 0x44444444

    corrected = []
    if trace["fast_dma_called"]:
        assert trace["hw_origin"] == (0, 0)
        for buf in trace["dma_lists"]:
            corrected.extend(unpack_ddx_sram(buf, rect_x, rect_y))
    elif trace["mismatch_called"]:
        assert trace["hw_origin"] == (rect_x, rect_y)
        sram_base = 0xFF080000 if split_ch == 1 else 0xFF0B0000
        hw_base_off = 0 if split_ch == 1 else 0x30000
        for off, ln in zip(trace["sram_offs"], trace["sram_lens"]):
            if ln > 0:
                raw = bytes(mu.mem_read(sram_base + (off - hw_base_off), ln))
                corrected.extend(unpack_ddx_sram(raw, 0, 0))

    expected_all = [
        (x, y) for (x, y) in (FACTORY_PIXELS + USER_PIXELS)
        if rect_x <= x < rect_x + rect_w and rect_y <= y < rect_y + rect_h
    ]
    return trace, sorted(set(corrected)), sorted(set(expected_all))


def run_all_tests(cp_bytes):
    assert hashlib.sha256(cp_bytes).hexdigest() == CP_SHA256
    assert cp_bytes[LIVE - BASE:LIVE - BASE + 4] == b"\x2b\x46\xff\xf7"
    assert not any(cp_bytes[CAVE - 16 - BASE:CAVE + len(CAVE_BYTES) + 16 - BASE])

    md = Cs(CS_ARCH_ARM, CS_MODE_THUMB)
    insns = list(md.disasm(CAVE_BYTES, CAVE))
    assert insns[0].mnemonic == "mov" and insns[0].op_str == "r3, r5"

    results = []
    # 1. Stock 16:9 movie modes -> fast-DMA untouched, 1 lookup only (no BASE lookup)
    for dm in (0x08C0, 0x0880, 0x28C0, 0x2880):
        for ch in (1, 2):
            tr, got, exp = run_end_to_end(cp_bytes, True, dm, STOCK_RECT_H, ch)
            assert tr["cave_entered"] and tr["fast_dma_called"] and not tr["mismatch_called"]
            assert tr["lookup_calls"] == 1
            assert got == exp, f"stock {dm:#x} ch={ch}: {got} != {exp}"
        results.append(f"stock 16:9 {dm:#06x} h={STOCK_RECT_H} L+R: fast-DMA exact (1 lookup)")

    # 2. Unpatched Open Gate -> reproduces the exact bug (Left shifted 366 rows, Right corrupted/dropped)
    tr_l, got_l, exp_l = run_end_to_end(cp_bytes, False, 0x08C0, OG_RECT_H, 1)
    tr_r, got_r, exp_r = run_end_to_end(cp_bytes, False, 0x08C0, OG_RECT_H, 2)
    assert tr_l["mismatch_called"] and not tr_l["cave_entered"] and got_l != exp_l
    assert tr_r["mismatch_called"] and not tr_r["cave_entered"] and got_r != exp_r
    results.append(f"unpatched OG 0x08c0 h={OG_RECT_H}: L={len(got_l)}/{len(exp_l)} wrong, R={len(got_r)}/{len(exp_r)} wrong (bug reproduced)")

    # 3. Patched Open Gate (all 4 drive modes, L & R, normal & flipped) -> 100% exact
    for dm in (0x08C0, 0x0880, 0x28C0, 0x2880):
        for ch in (1, 2):
            for fh, fv in ((0, 0), (1, 1)):
                tr, got, exp = run_end_to_end(cp_bytes, True, dm, OG_RECT_H, ch, flip_h=fh, flip_v=fv)
                assert tr["cave_entered"] and tr["mismatch_called"] and not tr["fast_dma_called"]
                assert tr["lookup_calls"] == 2
                assert got == exp, f"patched OG {dm:#x} h={OG_RECT_H} ch={ch} f=({fh},{fv}): {got} != {exp}"
        results.append(f"patched OG {dm:#06x} h={OG_RECT_H} L+R normal+flipped: 100% exact")

    # 4. Factory-only BASE (user never ran Pixel Mapping) -> 100% factory pixels exact
    rx, rw = SLICES[2]
    exp_r_fac = sorted({(x, y) for (x, y) in FACTORY_PIXELS if rx <= x < rx + rw and 0 <= y < OG_RECT_H})
    tr, got, _ = run_end_to_end(cp_bytes, True, 0x08C0, OG_RECT_H, 2, include_base_factory=True, include_base_user=False)
    assert tr["mismatch_called"] and got == exp_r_fac
    results.append(f"patched OG factory-only BASE ch=2: exact ({len(got)}/{len(exp_r_fac)} factory pixels)")

    # 5. Missing-BASE fail-safe -> graceful fallback to original desc, no crash
    tr, _, _ = run_end_to_end(cp_bytes, True, 0x08C0, OG_RECT_H, 1, include_base_factory=False, include_base_user=False)
    assert tr["cave_entered"] and tr["lookup_calls"] == 2 and tr["mismatch_called"]
    results.append("patched OG missing-BASE fail-safe: graceful fallback OK")

    # 6. Non-open-gate full-height still mode -> untouched fast-DMA (1 lookup)
    tr, got, exp = run_end_to_end(cp_bytes, True, STILL_MODE, STILL_RECT[3], 1)
    assert tr["cave_entered"] and tr["fast_dma_called"] and tr["lookup_calls"] == 1 and got == exp
    results.append(f"stock still {STILL_MODE:#06x} h={STILL_RECT[3]}: untouched fast-DMA (1 lookup)")

    # 7. Super 35 / crop movie mode -> untouched fast-DMA (1 lookup)
    tr, got, exp = run_end_to_end(cp_bytes, True, CROP_MOVIE_MODE, CROP_MOVIE_RECT[3], 1)
    assert tr["cave_entered"] and tr["fast_dma_called"] and tr["lookup_calls"] == 1 and got == exp
    results.append(f"stock crop movie {CROP_MOVIE_MODE:#06x}: untouched fast-DMA (1 lookup)")

    # 8. DDX globally disabled -> untouched (1 lookup, 0 loads)
    tr, _, _ = run_end_to_end(cp_bytes, True, 0x08C0, OG_RECT_H, 1, ddx_disabled=True)
    assert tr["cave_entered"] and tr["lookup_calls"] == 1 and not tr["fast_dma_called"] and not tr["mismatch_called"]
    results.append("DDX globally disabled: untouched (1 lookup, 0 loads)")

    return results, insns


def main():
    cp_arg = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("A7CII_CPAPP_B")
    if not cp_arg:
        raise SystemExit("Usage: python emu_ddxbase_a7cii.py /path/to/cpapp-b.bin  (or set A7CII_CPAPP_B)")
    cp = Path(cp_arg).read_bytes()
    res, insns = run_all_tests(cp)
    print(f"A7C II 2.01 ddxbase_a7cii_v1  CAVE @ {CAVE:#x}: {len(CAVE_BYTES)} bytes ({len(CAVE_WORDS)} words), COMMIT @ {LIVE:#x}: {COMMIT_WORD.hex()}")
    for i in insns:
        print(f"  {i.address:#08x}: {i.mnemonic:8s} {i.op_str}")
    print("--- ARM32 THUMB-2 EMULATION RESULTS ---")
    for line in res:
        print("  PASS:", line)
    print(f"ALL {len(res)} CASES PASSED (offline-emulated only; not yet run on physical A7C II hardware).")


if __name__ == "__main__":
    main()
