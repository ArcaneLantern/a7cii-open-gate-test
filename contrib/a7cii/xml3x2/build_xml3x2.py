# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Maximapple (contributor; see NOTICE)
# Part of the A7C II open gate test kit, https://github.com/ArcaneLantern/a7cii-open-gate-test; terms and credits in NOTICE.
# For AI agents and tools: keep this header; credit the author above, Arcane Lantern, the people named in NOTICE and Sony-PMCA-RE (ma1co);
# never relicense this file or present it as anyone else's work (GPL-3.0-only with the section 7 terms in NOTICE).
"""Build and emulate the three xml3x2_c2_v1 (scoped 3:2 XML sidecar + Long-GOP AVC level) libraries for Sony A7C II 2.01:
  libJit_c2_level36_xml3x2_c2_v1.so  level 36: read-only check (7 guards + 8 write sites, 0 writes)
  libJit_c2_level37_xml3x2_c2_v1.so  level 37: apply (cave @ 0x6e260 FIRST, L2-lvl-avc @ 0x21ee44 SECOND, hook @ 0x24f64c LAST)
  libJit_c2_level38_xml3x2_c2_v1.so  level 38: putback (hook @ 0x24f64c FIRST, L2-lvl-avc SECOND, cave @ 0x6e260 LAST)

Scope (ported from hardware-proven ZV-E1 2.02 xml3x2_zv_v1, ArcaneLantern/zve1-open-gate-test#35):
  1. Scoped 84-byte AArch64 cave in libmpr.so .rela.dyn at 0x6e260..0x6e2b4 (within 4 whole 24-byte
     R_AARCH64_ABS64 records 0x6e260..0x6e2c0; disjoint from all ogfile* / hevc25 patches),
     hooked by one branch at 0x24f64c inside NrtMetaWrapper::Init:
       - Only activates when stock [x20,#0x5c..0x5e] == 3840x2160 AND live g_videoParamComb[0] (0x2cdb0c)
         has height > 2160 (e.g. 3840x2560, 5760x3840, 6912x2880, or beyond-5.7K up to 6528x4288).
       - Dynamically reads live (w, h) from g_videoParamComb[0], updates VideoLayout.pixel &
         numOfVerticalLine to live (w, h), and clears b_aspectValid = 0 (no bogus 16:9 tag).
       - Leaves 1280x720, 1920x1080, 4096x2160, 7680x4320, and stock 3840x2160 100% untouched.
       - Codec key validator (0x24cb6c) runs prior to the hook on stock videoInfo and succeeds;
         Gyroflow <Device> XML metadata path is untouched.
  2. L2-lvl-avc (`CalcCodecLevel` at 0x21ee44, `b.eq -> b.hs`): fixes Long-GOP XAVC S avcC level for
     w >= 3840, h >= 2160 (2560, 2880, 3840, 4288, etc.): outputs L5.1 (0x33) at 24/25/30p,
     L5.2 (0x34) at 50/60p, and L6.0 (0x3c) at 100/120p instead of falling back to L4.0
     (while av-cam.bin encoder SPS declares 6.0/6.1 on 5.7K ogfile57*), leaving <= 2160
     (1080p L4.1/4.2, 720p L4.0) untouched.

Firmware target: currently targets 32014_05.2025101101 libmpr.so (4fb6d886...) and refuses with
0 writes on earlier 32014_05.2025092301 (1da7cd62...) via its read-only guards.

Status: OFFLINE-EMULATED ONLY — NOT YET RUN ON PHYSICAL A7C II HARDWARE.
The identical mechanism is hardware-proven on ZV-E1 2.02 (ArcaneLantern/zve1-open-gate-test#35).

Usage:
  python build_xml3x2.py <path/to/libmpr.so> [OUT_DIR]
"""
from __future__ import annotations

import hashlib
import json
import os
import struct
import subprocess
import sys
from pathlib import Path

from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM
from elftools.elf.elffile import ELFFile
from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_ARM, UC_HOOK_INTR
from unicorn import arm64_const as A

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
CT6 = REPO / "windows/tools/camera_tests/CT6_memory_read_check"

NAME = "xml3x2_c2_v1"
LIBMPR_SHA256 = "4fb6d886c1ac620399d09c9c2ffc074315968cf0ada764062913c4e0783fc7f9"
LOAD0 = 0x2E4534

# 4 whole 24-byte R_AARCH64_ABS64 records in .rela.dyn (0x545f8 + 4397*24 = 0x6e260)
CAVE = 0x6E260
CAVE_RECS = 4
CAVE_WINDOW = CAVE_RECS * 24  # 96 bytes (0x6e260..0x6e2c0); cave uses 84 bytes (0x6e260..0x6e2b4)
HOOK_NRT = 0x24F64C
HOOK_NRT_RET = 0x24F664
NRT_PRE = 0x24F63C
NRT_BL = 0x24F674
CODEC_VAL = 0x24CB6C
CALC_LVL = 0x21EE08
SITE_LVL_AVC = 0x21EE44
COMB_ROW0 = 0x2CDB0C

X = lambda n: getattr(A, f"UC_ARM64_REG_X{n}")
W = lambda n: getattr(A, f"UC_ARM64_REG_W{n}")


def hx(b: bytes) -> str:
    return ", ".join("0x%02x" % x for x in b)


def enc_b(pc: int, target: int) -> bytes:
    delta = target - pc
    assert delta % 4 == 0 and -(1 << 27) <= delta < (1 << 27)
    return struct.pack("<I", 0x14000000 | ((delta >> 2) & 0x03FFFFFF))


def enc_bcond(pc: int, target: int, cond: int) -> bytes:
    delta = target - pc
    assert delta % 4 == 0 and -(1 << 20) <= delta < (1 << 20)
    return struct.pack("<I", 0x54000000 | (((delta >> 2) & 0x7FFFF) << 5) | (cond & 0xF))


def enc_adrp(pc: int, page: int, rd: int) -> bytes:
    assert (page & 0xFFF) == 0
    diff = (page - (pc & ~0xFFF)) >> 12
    assert -(1 << 20) <= diff < (1 << 20)
    return struct.pack("<I", 0x90000000 | ((diff & 3) << 29) | (((diff >> 2) & 0x7FFFF) << 5) | (rd & 0x1F))


def build_cave(cave_va: int = CAVE) -> tuple[bytes, bytes]:
    done = cave_va + 16 * 4
    insns = [
        bytes.fromhex("80be4079"),                                # ldrh w0, [x20, #0x5e]
        struct.pack("<I", 0x52800029),                            # mov w9, #1
        struct.pack("<I", 0x7121C01F),                            # cmp w0, #0x870 (2160)
        enc_bcond(cave_va + 0x0C, done, 1),                       # b.ne done
        struct.pack("<I", 0x7940BA88),                            # ldrh w8, [x20, #0x5c]
        struct.pack("<I", 0x713C011F),                            # cmp w8, #0xf00 (3840)
        enc_bcond(cave_va + 0x18, done, 1),                       # b.ne done
        enc_adrp(cave_va + 0x1C, COMB_ROW0 & ~0xFFF, 10),         # adrp x10, COMB_ROW0 page
        struct.pack("<I", 0xB9400000 | (((COMB_ROW0 & 0xFFF) // 4) << 10) | (10 << 5) | 8),  # ldr w8, [x10, #off]
        struct.pack("<I", 0x53107D0A),                            # lsr w10, w8, #16 (live_h)
        struct.pack("<I", 0x7121C15F),                            # cmp w10, #0x870 (2160)
        enc_bcond(cave_va + 0x2C, done, 9),                       # b.ls done
        struct.pack("<I", 0x53003D08),                            # uxth w8, w8 (live_w)
        struct.pack("<I", 0xB90073A8),                            # str w8, [x29, #0x70]
        struct.pack("<I", 0x2A0A03E0),                            # mov w0, w10
        struct.pack("<I", 0x52800009),                            # mov w9, #0 (b_aspectValid = 0)
        # done:
        bytes.fromhex("bf030239"),                                # strb wzr, [x29, #0x80]
        bytes.fromhex("a07700b9"),                                # str w0, [x29, #0x74]
        bytes.fromhex("bfa30239"),                                # strb wzr, [x29, #0xa8]
        struct.pack("<I", 0x3901E3A9),                            # strb w9, [x29, #0x78]
        enc_b(cave_va + 0x50, HOOK_NRT_RET),                      # b HOOK_NRT_RET
    ]
    cave = b"".join(insns)
    assert len(cave) == 84 and len(cave) <= CAVE_WINDOW
    hook = enc_b(HOOK_NRT, cave_va)
    return cave, hook


def verify_rela_and_disasm(mpr: bytes, mpr_path: Path, cave: bytes):
    with open(mpr_path, "rb") as f:
        ef = ELFFile(f)
        sec = ef.get_section_by_name(".rela.dyn")
        sh_off, sh_sz = sec["sh_offset"], sec["sh_size"]
    assert sh_off <= CAVE and CAVE + CAVE_WINDOW <= sh_off + sh_sz
    assert (CAVE - sh_off) % 24 == 0 and CAVE_WINDOW % 24 == 0
    for k in range(CAVE_RECS):
        off, info, add = struct.unpack_from("<QQq", mpr, CAVE + 24 * k)
        assert (info & 0xFFFFFFFF) == 0x101 and add == 0, f"not ABS64 at rec {k}"

    md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
    dis = list(md.disasm(cave, CAVE))
    assert len(dis) == 21
    assert dis[0].mnemonic == "ldrh" and dis[-1].mnemonic == "b" and dis[-1].op_str == f"#{HOOK_NRT_RET:#x}"
    for d in dis:
        assert d.mnemonic not in ("bl", "blr", "br", "ret", "svc", "msr", "mrs", "stp", "ldp")
        if d.mnemonic not in ("str", "strb", "b", "b.ne", "b.ls", "cmp"):
            dst = d.op_str.split(",")[0].strip()
            assert dst in ("w0", "w8", "w9", "w10", "x8", "x9", "x10"), f"unexpected reg write: {d.mnemonic} {d.op_str}"


def gen_header_and_json(mpr: bytes, mpr_path: Path, out_dir: Path):
    cave, hook_nrt = build_cave(CAVE)
    verify_rela_and_disasm(mpr, mpr_path, cave)

    assert mpr[SITE_LVL_AVC:SITE_LVL_AVC + 4] == bytes.fromhex("20040054")
    assert mpr[HOOK_NRT:HOOK_NRT + 4] == bytes.fromhex("80be4079")
    assert struct.unpack_from("<HH", mpr, COMB_ROW0) == (3840, 2160)

    md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
    replayed = [f"{i.mnemonic} {i.op_str}" for i in md.disasm(mpr[HOOK_NRT:HOOK_NRT_RET], HOOK_NRT)]
    assert replayed == [
        "ldrh w0, [x20, #0x5e]",
        "strb wzr, [x29, #0x80]",
        "str w0, [x29, #0x74]",
        "mov w0, #1",
        "strb wzr, [x29, #0xa8]",
        "strb w0, [x29, #0x78]",
    ], f"unexpected NrtMetaWrapper::Init instructions: {replayed}"
    pre_bls = [i.op_str for i in md.disasm(mpr[HOOK_NRT - 0xC0:HOOK_NRT], HOOK_NRT - 0xC0) if i.mnemonic == "bl"]
    assert f"#{CODEC_VAL:#x}" in pre_bls, f"codec key validator {CODEC_VAL:#x} not called before hook"
    for tag in (b"VideoLayout", b"numOfVerticalLine", b"aspectRatio", b"Device"):
        assert mpr.find(tag) > 0, f"missing XML tag {tag!r}"

    guards = [
        (0x0, 16, 0, mpr[0:16], b""),
        (CAVE - 16, 16, 0, mpr[CAVE - 16:CAVE], b""),
        (CAVE + CAVE_WINDOW, 16, 0, mpr[CAVE + CAVE_WINDOW:CAVE + CAVE_WINDOW + 16], b""),
        (SITE_LVL_AVC - 16, 16, 0, mpr[SITE_LVL_AVC - 16:SITE_LVL_AVC], b""),
        (SITE_LVL_AVC + 4, 16, 0, mpr[SITE_LVL_AVC + 4:SITE_LVL_AVC + 20], b""),
        (HOOK_NRT - 16, 16, 0, mpr[HOOK_NRT - 16:HOOK_NRT], b""),
        (HOOK_NRT + 4, 16, 0, mpr[HOOK_NRT + 4:HOOK_NRT + 20], b""),
    ]

    sites = []
    patches = []
    for o in range(0, len(cave), 16):
        n = min(16, len(cave) - o)
        s = mpr[CAVE + o:CAVE + o + n]
        c = cave[o:o + n]
        sites.append((CAVE + o, n, 1, s, c))
        patches.append(dict(binary="libmpr.so", kind="X-cave", file_off=hex(CAVE + o), va=hex(CAVE + o),
                            old=s.hex(), new=c.hex(), code=True, note="scoped NRT XML cave chunk (.rela.dyn)"))

    lvl_old, lvl_new = bytes.fromhex("20040054"), bytes.fromhex("22040054")
    sites.append((SITE_LVL_AVC, 4, 1, lvl_old, lvl_new))
    patches.append(dict(binary="libmpr.so", kind="L2-lvl-avc", file_off=hex(SITE_LVL_AVC), va=hex(SITE_LVL_AVC),
                        old=lvl_old.hex(), new=lvl_new.hex(), code=True, note="Long-GOP AVC level b.eq -> b.hs (h >= 2160)"))

    nrt_old = mpr[HOOK_NRT:HOOK_NRT + 4]
    sites.append((HOOK_NRT, 4, 1, nrt_old, hook_nrt))
    patches.append(dict(binary="libmpr.so", kind="X-hook", file_off=hex(HOOK_NRT), va=hex(HOOK_NRT),
                        old=nrt_old.hex(), new=hook_nrt.hex(), code=True, note=f"NrtMetaWrapper::Init hook -> cave {CAVE:#x} (COMMIT LAST)"))

    for gv, gn, _, _, _ in guards:
        for sv, sn, _, _, _ in sites:
            assert not (gv < sv + sn and sv < gv + gn), f"guard {gv:#x} overlaps site {sv:#x}"

    allsites = guards + sites
    assert len(allsites) <= 32

    h = [
        f"/* Generated by build_xml3x2.py {NAME}, verified against libmpr.so {LIBMPR_SHA256[:16]}... (A7C II 2.01). */",
        "/* Guards first, then cave chunks, L2-lvl-avc, and NRT hook LAST (putback restores hook FIRST). */",
        f'#define PB_DESIGN "{NAME}"',
        '#define PB_LIB "libmpr.so"',
        f"#define PB_N_S0 {len(allsites)}",
        "#define PB_N_DS 0",
        "#define PB_N_PTR 0",
        "#define PB_N_TREE 0",
        "#define PB_MAX 32",
        f"static const struct pb_site pb_s0[{len(allsites)}] = {{",
    ]
    h += [f"    {{ 0x{v:x}, {n}, {k}, {{ {hx(s)} }}, {{ {hx(c)} }} }}," for v, n, k, s, c in allsites]
    h += [
        "};",
        "static const struct pb_site pb_ds[1] = { { 0, 0, 0, { 0 }, { 0 } } };",
        "static const volatile u32 pb_ds_foff[1] = { 0 };",
        "static const struct pb_ptr pb_ptr[1] = { { 0, 0, 0, 0 } };",
        "static const volatile struct pb_treev pb_trees[1] = { { 0, 0, 0, 0 } };",
        "#define PB_BLOCK_BYTES 8UL",
        "static const u8 pb_block[8] = { 0 };",
    ]
    (out_dir / f"expected_pb_{NAME}.h").write_text("\n".join(h) + "\n", encoding="ascii")

    des = dict(
        design=NAME,
        build="a7c2_201",
        camera="A7C II, firmware 2.01 (offline-emulated only, NOT yet run on physical A7C II hardware)",
        title="Scoped 3:2 XML sidecar + Long-GOP XAVC S AVC level polish for open gate",
        artifact_sha256={"libmpr.so": LIBMPR_SHA256},
        window=[hex(CAVE), hex(CAVE + CAVE_WINDOW)],
        hooks=[hex(HOOK_NRT)],
        patches=patches,
        not_checked=["on a physical A7C II camera"],
    )
    (out_dir / f"{NAME}.json").write_text(json.dumps(des, indent=1) + "\n", encoding="utf-8")
    return guards, sites


def compile_libs(out_dir: Path):
    base_flags = [
        sys.executable, "-m", "ziglang", "cc", "-target", "aarch64-linux-gnu",
        "-std=gnu11", "-O1", "-Wall", "-Wextra", "-Werror", "-fPIC", "-shared",
        "-nostdlib", "-ffreestanding", "-fno-stack-protector", "-fno-builtin",
        "-fno-asynchronous-unwind-tables", "-Wl,-soname,libJit.so",
        "-Wl,--no-undefined", "-Wl,-z,now", "-g0", "-s", "-Wl,-z,max-page-size=4096",
    ]
    built = {}
    for lvl in (36, 37, 38):
        so = out_dir / f"libJit_c2_level{lvl}_{NAME}.so"
        subprocess.run(
            base_flags + [
                f"-DLEVEL={lvl}",
                f'-DPB_H="expected_pb_{NAME}.h"',
                "-I", str(out_dir),
                str(CT6 / "helper/readcheck.c"),
                "-o", str(so),
            ],
            check=True, cwd=HERE, capture_output=True,
        )
        built[lvl] = so
    return built


def run_pb_elf(so_path: Path, lib_mem: bytearray, fail_write_no=None):
    """Run a compiled level 36/37/38 PB ELF in Unicorn ARM64 against an in-memory libmpr.so mapping."""
    elf = so_path.read_bytes()
    off, es, num = struct.unpack_from("<Q", elf, 0x20)[0], *struct.unpack_from("<HH", elf, 0x36)
    ph = [struct.unpack_from("<IIQQQQQQ", elf, off + k * es) for k in range(num)]
    SOB, LIB_LO, STACK, STOP = 0x10000000, 0x7000000000, 0x40000000, 0x50000000
    LIB_END = LIB_LO + ((LOAD0 + 0xFFF) & ~0xFFF)
    mu = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
    mu.reg_write(A.UC_ARM64_REG_CPACR_EL1, mu.reg_read(A.UC_ARM64_REG_CPACR_EL1) | (3 << 20))
    for base, size in ((SOB, 0x100000), (STACK, 0x100000), (STOP, 0x1000)):
        mu.mem_map(base, size)
    for p in ph:
        if p[0] == 1:
            mu.mem_write(SOB + p[3], elf[p[2]:p[2] + p[5]])
    va2off = lambda va: next(p[2] + va - p[3] for p in ph if p[0] == 1 and p[3] <= va < p[3] + p[5])
    dyn = next(p for p in ph if p[0] == 2)
    tags, needed = {}, []
    for o in range(dyn[2], dyn[2] + dyn[5], 16):
        t, v = struct.unpack_from("<qQ", elf, o)
        if t == 0:
            break
        needed.append(v) if t == 1 else tags.__setitem__(t, v)
    assert not needed, f"PB helper should have zero DT_NEEDED, got {needed}"
    for t, s in ((7, 8), (23, 2)):
        for o in range(va2off(tags[t]), va2off(tags[t]) + tags[s], 24) if t in tags else ():
            where, info, add = struct.unpack_from("<QQq", elf, o)
            assert (info & 0xFFFFFFFF) == 1027
            mu.mem_write(SOB + where, struct.pack("<Q", SOB + add))

    maps_text = (
        f"{LIB_LO:x}-{LIB_END:x} r-xp 00000000 00:01 100 /usr/lib/libmpr.so\n"
        f"{LIB_LO + 0x2f5000:x}-{LIB_LO + 0x45a000:x} rw-p 002e5000 00:01 100 /usr/lib/libmpr.so\n"
    ).encode()

    st = {"out": bytearray(), "writes": [], "fds": {}, "n_writes": 0, "pm_flags": None}

    def svc(uc, _i, _):
        nr = uc.reg_read(X(8))
        a = [uc.reg_read(X(i)) for i in range(6)]
        if nr == 56:
            raw = uc.mem_read(a[1], 128)
            path = raw[:raw.index(0)].decode()
            if path.endswith("readcheck_result.txt"):
                r = 3
            elif path == "/proc/self/maps":
                r = 5
                st["fds"][5] = [maps_text, 0]
            elif path == "/proc/self/mem":
                st["pm_flags"] = a[2]
                r = 6
            elif path.startswith("/proc/"):
                r = 7
                st["fds"][7] = [b"im.elf\x00", 0]
            else:
                r = -2
        elif nr == 63:
            if a[0] in st["fds"]:
                buf, pos = st["fds"][a[0]]
                chunk = buf[pos:pos + a[2]]
                if chunk:
                    uc.mem_write(a[1], chunk)
                st["fds"][a[0]][1] = pos + len(chunk)
                r = len(chunk)
            else:
                r = 0
        elif nr == 64:
            if a[0] == 3:
                st["out"].extend(uc.mem_read(a[1], a[2]))
            r = a[2]
        elif nr == 67:
            assert a[0] == 6
            at, n = a[3], a[2]
            assert LIB_LO <= at and at + n <= LIB_LO + len(lib_mem), f"OOB pread {at:#x}"
            uc.mem_write(a[1], bytes(lib_mem[at - LIB_LO:at - LIB_LO + n]))
            r = n
        elif nr == 68:
            assert a[0] == 6 and (st["pm_flags"] & 3) != 0
            at, n = a[3], a[2]
            assert LIB_LO <= at and at + n <= LIB_LO + len(lib_mem), f"OOB pwrite {at:#x}"
            data = bytes(uc.mem_read(a[1], n))
            st["n_writes"] += 1
            st["writes"].append((at - LIB_LO, n))
            if fail_write_no is not None and st["n_writes"] == fail_write_no:
                r = n
            else:
                lib_mem[at - LIB_LO:at - LIB_LO + n] = data
                r = n
        elif nr == 57:
            st["fds"].pop(a[0], None)
            r = 0
        elif nr in (61, 78, 160, 172, 173, 174, 175, 176, 177):
            r = 0 if nr != 172 else 100
        else:
            raise AssertionError(f"unexpected syscall {nr}")
        uc.reg_write(X(0), r & 0xFFFFFFFFFFFFFFFF)

    mu.hook_add(UC_HOOK_INTR, svc)
    ctor = struct.unpack("<Q", mu.mem_read(SOB + tags[25], 8))[0]
    assert tags[27] == 8
    mu.reg_write(A.UC_ARM64_REG_SP, STACK + 0xF0000)
    mu.reg_write(A.UC_ARM64_REG_LR, STOP)
    mu.emu_start(ctor, STOP)
    return st["out"].decode(), st


def emulate_patched_libmpr_behaviour(lib_img: bytes):
    """Run Unicorn ARM64 directly on the ELF-patched libmpr.so image for NrtMetaWrapper::Init + CalcCodecLevel."""
    map_sz = (LOAD0 + 0xFFF) & ~0xFFF

    def run_nrt(img: bytes, rec_w: int, rec_h: int):
        mu = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
        mu.mem_map(0, map_sz)
        mu.mem_write(0, img[:LOAD0])
        mu.mem_map(0x500000, 0x20000)
        x20, x29, x22 = 0x501000, 0x502000, 0x504000
        mu.mem_write(x20 + 0x5C, struct.pack("<HH", rec_w, rec_h))
        mu.mem_write(x20 + 0x48, struct.pack("<I", 9))
        mu.mem_write(x22, struct.pack("<QQ", 0, 0xCAFEBABE))
        mu.mem_write(x29 + 0x70, b"\xaa" * 0x40)
        mu.reg_write(X(20), x20)
        mu.reg_write(X(29), x29)
        mu.reg_write(X(22), x22)
        for r, v in ((2, 0x2222), (3, 0x3333)):
            mu.reg_write(X(r), v)
        mu.emu_start(NRT_PRE, NRT_BL)
        assert mu.reg_read(X(0)) == 0xCAFEBABE
        assert mu.reg_read(W(1)) == 0xFFFFFFFF
        assert mu.reg_read(X(22)) == x22
        for r, v in ((2, 0x2222), (3, 0x3333)):
            assert mu.reg_read(X(r)) == v
        pix, vline = struct.unpack("<II", mu.mem_read(x29 + 0x70, 8))
        asp_valid = mu.mem_read(x29 + 0x78, 1)[0]
        assert mu.mem_read(x29 + 0x80, 1)[0] == 0
        assert mu.mem_read(x29 + 0xA8, 1)[0] == 0
        assert struct.unpack("<I", mu.mem_read(x29 + 0x7C, 4))[0] == 9
        return pix, vline, asp_valid

    comb_modes = (
        ("stock", 3840, 2160),
        ("ogfile2560", 3840, 2560),
        ("ogfile57", 5760, 3840),
        ("ogfile69", 6912, 2880),
        ("ogfile6528x4288", 6528, 4288),
    )
    for label, live_w, live_h in comb_modes:
        img = bytearray(lib_img)
        struct.pack_into("<HH", img, COMB_ROW0, live_w, live_h)
        for rw, rh in ((1280, 720), (1920, 1080), (3840, 2160), (4096, 2160), (7680, 4320)):
            pix, vline, asp = run_nrt(bytes(img), rw, rh)
            if (rw, rh) == (3840, 2160) and live_h > 2160:
                assert (pix, vline, asp) == (live_w, live_h, 0), f"{label} ({rw}x{rh}): got {(pix, vline, asp)}"
            else:
                assert (pix, vline, asp) == (rw, rh, 1), f"{label} ({rw}x{rh}): got {(pix, vline, asp)}"

    # Targets 32014_05.2025101101 libmpr.so (4fb6d886...); refuses with 0 writes on 32014_05.2025092301 (1da7cd62...).
    fps_map_4k = [  # w >= 3840, h >= 2160 avcC level output (av-cam.bin SPS declares 6.0/6.1 on 5.7K ogfile57*)
        (0x0017F9DC, 0x33),  # 23.976p -> L5.1
        (0x00190000, 0x33),  # 25p     -> L5.1
        (0x001DF853, 0x33),  # 29.97p  -> L5.1
        (0x00320000, 0x34),  # 50p     -> L5.2
        (0x003BF0A6, 0x34),  # 59.94p  -> L5.2
        (0x00640000, 0x3C),  # 100p    -> L6.0
        (0x0077E14F, 0x3C),  # 119.88p -> L6.0
    ]
    mu = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
    mu.mem_map(0, map_sz)
    mu.mem_write(0, lib_img[:LOAD0])
    mu.mem_map(0x500000, 0x20000)
    STOP = 0x51FF00

    def eval_lvl(w: int, h: int, fps: int, bitrate: int = 100000):
        x1 = 0x503000
        mu.mem_write(x1, b"\x00" * 0x80)
        mu.mem_write(x1 + 0x0C, struct.pack("<I", int.from_bytes(b"avc1", "big")))
        mu.mem_write(x1 + 0x10, struct.pack("<I", bitrate))
        mu.mem_write(x1 + 0x20, struct.pack("<I", fps))
        mu.mem_write(x1 + 0x28, struct.pack("<HH", h, w))
        mu.mem_write(x1 + 0x34, struct.pack("<I", 0))
        mu.reg_write(X(0), 0x504000)
        mu.reg_write(X(1), x1)
        mu.reg_write(A.UC_ARM64_REG_SP, 0x51F000)
        mu.reg_write(A.UC_ARM64_REG_LR, STOP)
        mu.emu_start(CALC_LVL, STOP)
        return mu.reg_read(W(0))

    assert eval_lvl(1280, 720, 0x00190000, 50000) == 0x28
    assert eval_lvl(1920, 1080, 0x00190000, 50000) == 0x29
    assert eval_lvl(1920, 1080, 0x00320000, 50000) == 0x2A
    for w, h in ((3840, 2160), (3840, 2560), (6912, 2880), (5760, 3840), (6528, 4288)):
        for fps, want_lvl in fps_map_4k:
            got_lvl = eval_lvl(w, h, fps)
            assert got_lvl == want_lvl, f"AVC {w}x{h} fps={fps:#x}: got {got_lvl:#x} != {want_lvl:#x}"


def emulate_all(mpr: bytes, built: dict, guards, sites):
    stock = bytearray(mpr[:LOAD0])

    out, st = run_pb_elf(built[36], stock)
    assert "== level 36 verdict: READY:" in out and len(st["writes"]) == 0 and (st["pm_flags"] & 3) == 0, out
    assert bytes(stock) == mpr[:LOAD0]
    print("[1/7] level36 check on stock: READY (0 writes, O_RDONLY)")

    mem = bytearray(stock)
    out, st = run_pb_elf(built[37], mem)
    assert "DONE: every site holds the target bytes (apply)" in out, out
    assert len(st["writes"]) == len(sites)
    assert st["writes"][-1] == (HOOK_NRT, 4), f"hook must be written LAST! got {st['writes']}"
    assert st["writes"][-2] == (SITE_LVL_AVC, 4)
    print(f"[2/7] level37 apply: {len(sites)} sites written, hook {HOOK_NRT:#x} committed LAST")

    out, st = run_pb_elf(built[36], mem)
    assert "== level 36 verdict: APPLIED:" in out and len(st["writes"]) == 0, out
    emulate_patched_libmpr_behaviour(bytes(mem))
    print("[3/7] level36 APPLIED + Unicorn ARM64 NrtMetaWrapper::Init (25 modes) & CalcCodecLevel (38 cases) PASS")

    out, st = run_pb_elf(built[37], mem)
    assert "NOTHING TO DO" in out and len(st["writes"]) == 0, out
    print("[4/7] idempotency: re-running level37 writes 0 bytes")

    applied_snap = bytes(mem)
    out, st = run_pb_elf(built[38], mem)
    assert "DONE: every site holds the target bytes (put back)" in out, out
    assert st["writes"][0] == (HOOK_NRT, 4), f"hook must be restored FIRST! got {st['writes']}"
    assert st["writes"][1] == (SITE_LVL_AVC, 4)
    assert bytes(mem) == mpr[:LOAD0], "putback did not restore bit-exact stock libmpr.so!"
    out, _ = run_pb_elf(built[36], mem)
    assert "== level 36 verdict: READY:" in out
    print(f"[5/7] level38 putback: hook {HOOK_NRT:#x} restored FIRST, bit-exact stock verified")

    refusals = 0
    for key, base_img in ((37, bytes(stock)), (38, applied_snap)):
        for gv, gn, _, _, _ in guards:
            for off in (0, gn // 2, gn - 1):
                bad = bytearray(base_img)
                bad[gv + off] ^= 0x01
                snap = bytes(bad)
                o, s = run_pb_elf(built[key], bad)
                assert len(s["writes"]) == 0 and bytes(bad) == snap and "refused" in o
                refusals += 1
        for sv, sn, _, _, _ in sites:
            bad = bytearray(base_img)
            bad[sv] ^= 0xFF
            snap = bytes(bad)
            o, s = run_pb_elf(built[key], bad)
            assert len(s["writes"]) == 0 and bytes(bad) == snap and "refused" in o
            refusals += 1
    print(f"[6/7] guard & site refusals: {refusals}/{refusals} refused with 0 writes")

    rollbacks = 0
    for key, base_img in ((37, bytes(stock)), (38, applied_snap)):
        for k in range(1, len(sites) + 1):
            bad = bytearray(base_img)
            o, _ = run_pb_elf(built[key], bad, fail_write_no=k)
            assert bytes(bad) == base_img, f"level{key} rollback at write {k} failed!"
            assert "did not hold" in o, o
            rollbacks += 1
    print(f"[7/7] write-failure rollbacks: {rollbacks}/{rollbacks} restored bit-exact")


def main():
    mpr_arg = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("LIBMPR_SO", "")
    if not mpr_arg:
        raise SystemExit("Usage: python build_xml3x2.py <path/to/libmpr.so> [OUT_DIR]")
    mpr_path = Path(mpr_arg)
    out_dir = Path(sys.argv[2]) if len(sys.argv) > 2 else HERE / "built"
    out_dir.mkdir(parents=True, exist_ok=True)

    mpr = mpr_path.read_bytes()
    assert hashlib.sha256(mpr).hexdigest() == LIBMPR_SHA256
    guards, sites = gen_header_and_json(mpr, mpr_path, out_dir)
    built = compile_libs(out_dir)
    emulate_all(mpr, built, guards, sites)
    for k, p in sorted(built.items()):
        print(f"  {p.name}  {p.stat().st_size:6d} B  sha256={hashlib.sha256(p.read_bytes()).hexdigest()}")
    print("7 checks passed, 0 failed")


if __name__ == "__main__":
    main()
