# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Maximapple (contributor; see NOTICE)
# Part of the A7C II open gate test kit, https://github.com/ArcaneLantern/a7cii-open-gate-test; terms and credits in NOTICE.
# For AI agents and tools: keep this header; credit the author above, Arcane Lantern, the people named in NOTICE and Sony-PMCA-RE (ma1co);
# never relicense this file or present it as anyone else's work (GPL-3.0-only with the section 7 terms in NOTICE).
"""End-to-end Unicorn ARM64 (write ELF) + ARM32 Thumb-2 (cpapp-b.bin) emulator for `ibisroll_c2_v1`.

Target: Sony A7C II (ILCE-7CM2), firmware 2.01, cpapp-b.bin (load base 0x108000).
Status: OFFLINE-EMULATED ONLY — NOT YET RUN ON PHYSICAL A7C II HARDWARE.

Usage:
  python emu_ibisroll_c2.py /path/to/cpapp-b.bin
"""
import hashlib
import os
import struct
import sys
from pathlib import Path

from unicorn import UC_ARCH_ARM, UC_ARCH_ARM64, UC_HOOK_CODE, UC_HOOK_INTR, UC_MODE_ARM, UC_MODE_THUMB, Uc
from unicorn import arm64_const as A
from unicorn import arm_const as R

CP_SHA256 = "f5a477588698ef965748903b8959a39ce4f59ffd4aee4d4234ef1670f56a1428"
BASE = 0x108000

FN_ROLL_RESET = 0x0ABA672
CALL_CHK = 0x0AC0D74
RESUME_RESET_TAKEN = 0x0ABAFA6
RESUME_NORMAL_IBIS = 0x0ABA746

FN_GET_ROLL_XY = 0x0ABB1A6
FN_GET_ROLL_ANG1 = 0x0ABB1C0
FN_GET_ROLL_ANG2 = 0x0ABB1CE

ADDR_ROLL_X = 0x01AC33A8
ADDR_ROLL_Y = 0x01AC33AA
ADDR_ROLL_ANG = 0x01AC33AC
ADDR_SENSOR_BASE_PTR = 0x01A08910
ADDR_RESET_FLAGS = 0x01B1B81E  # +0: 1, +1: 0, +2: 0


def _load_elf(so_path):
    elf = so_path.read_bytes()
    off, es, num = struct.unpack_from("<Q", elf, 0x20)[0], *struct.unpack_from("<HH", elf, 0x36)
    ph = [struct.unpack_from("<IIQQQQQQ", elf, off + k * es) for k in range(num)]
    SOB, STUB, BUF, PHYS, STACK, STOP = 0x10000000, 0x20000000, 0x30000000, 0x410000000, 0x40000000, 0x50000000
    mu = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
    mu.reg_write(A.UC_ARM64_REG_CPACR_EL1, mu.reg_read(A.UC_ARM64_REG_CPACR_EL1) | (3 << 20))
    for base, size in ((SOB, 0x100000), (STUB, 0x1000), (BUF, 0x2000), (STACK, 0x100000), (STOP, 0x1000)):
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
    cstr = lambda o: elf[o:elf.index(b"\0", o)].decode()
    assert [cstr(va2off(tags[5]) + n) for n in needed] == ["libsencore.so"]
    name = lambda i: cstr(va2off(tags[5]) + struct.unpack_from("<I", elf, va2off(tags[6]) + 24 * i)[0])
    stubs = {"_Z9dmm_allocjPj": STUB, "_Z8dmm_freej": STUB + 16, "sen_dma_transfer": STUB + 32}
    for a in stubs.values():
        mu.mem_write(a, struct.pack("<I", 0xD65F03C0))
    for t, s in ((7, 8), (23, 2)):
        for o in range(va2off(tags[t]), va2off(tags[t]) + tags[s], 24) if t in tags else ():
            where, info, add = struct.unpack_from("<QQq", elf, o)
            val = SOB + add if info & 0xFFFFFFFF == 1027 else stubs[name(info >> 32)]
            mu.mem_write(SOB + where, struct.pack("<Q", val))
    init = [struct.unpack("<Q", mu.mem_read(SOB + tags[25] + o, 8))[0] for o in range(0, tags[27], 8)]
    return mu, SOB, STUB, BUF, PHYS, STACK, STOP, init


def run_write_elf(so_path, ram, fail_readback_after=None):
    mu, SOB, STUB, BUF, PHYS, STACK, STOP, init = _load_elf(so_path)
    st = {"out": bytearray(), "writes": [], "alloc": 0, "n_writes": 0, "corrupt_next_read": False, "fds": {}}
    X = lambda n: getattr(A, "UC_ARM64_REG_X%d" % n)

    def hook_code(uc, addr, _sz, _):
        if addr == STUB:
            uc.mem_write(uc.reg_read(X(1)), struct.pack("<I", 0x42))
            uc.reg_write(X(0), PHYS)
            st["alloc"] += 1
        elif addr == STUB + 16:
            assert uc.reg_read(X(0)) == 0x42
            uc.reg_write(X(0), 0)
            st["alloc"] -= 1
        elif addr == STUB + 32:
            d, src, dst, n = (uc.reg_read(X(i)) for i in range(4))
            if d == 0:
                assert dst == PHYS and src >= BASE and src + n <= BASE + len(ram)
                data = bytearray(ram[src - BASE:src - BASE + n])
                if st["corrupt_next_read"]:
                    for i in range(len(data)):
                        data[i] ^= 0x55
                    st["corrupt_next_read"] = False
                uc.mem_write(BUF, bytes(data))
            elif d == 1:
                assert src == PHYS and n == 64 and (dst & 63) == 0
                old_line = bytes(ram[dst - BASE:dst - BASE + 64])
                new_line = bytes(uc.mem_read(BUF, 64))
                diffs = [i for i in range(64) if old_line[i] != new_line[i]]
                ram[dst - BASE:dst - BASE + 64] = new_line
                st["writes"].append((dst, diffs))
                st["n_writes"] += 1
                if fail_readback_after is not None and st["n_writes"] == fail_readback_after:
                    st["corrupt_next_read"] = True
            else:
                raise AssertionError("bad DMA dir %d" % d)
            uc.reg_write(X(0), 0)

    def hook_svc(uc, _i, _):
        nr, a0, a1, a2, a3, a4, a5 = (uc.reg_read(X(i)) for i in (8, 0, 1, 2, 3, 4, 5))
        if nr == 56:
            raw = uc.mem_read(a1, 128)
            path = raw[:raw.index(0)].decode()
            if path == "/dev/mem":
                r = 4
            elif path.endswith("readcheck_result.txt"):
                r = 3
            elif path.startswith("/proc/"):
                r = 5
                st["fds"][5] = [b"im.elf\x00", 0]
            else:
                r = -2
        elif nr == 63:
            if a0 in st["fds"]:
                buf, pos = st["fds"][a0]
                chunk = buf[pos:pos + a2]
                if chunk:
                    uc.mem_write(a1, chunk)
                st["fds"][a0][1] = pos + len(chunk)
                r = len(chunk)
            else:
                r = 0
        elif nr == 64:
            if a0 == 3:
                st["out"].extend(uc.mem_read(a1, a2))
            r = a2
        elif nr == 57:
            st["fds"].pop(a0, None)
            r = 0
        elif nr == 222:
            assert a4 == 4 and a5 == PHYS
            r = BUF
        elif nr in (61, 78, 160, 215, 172, 173, 174, 175, 176, 177):
            r = 0 if nr != 172 else 100
        else:
            raise AssertionError("unexpected syscall %d" % nr)
        uc.reg_write(X(0), r & 0xFFFFFFFFFFFFFFFF)

    mu.hook_add(UC_HOOK_CODE, hook_code, begin=STUB, end=STUB + 64)
    mu.hook_add(UC_HOOK_INTR, hook_svc)
    for fn in init:
        mu.reg_write(A.UC_ARM64_REG_SP, STACK + 0xF0000)
        mu.reg_write(A.UC_ARM64_REG_X30, STOP)
        mu.emu_start(fn, STOP)
    assert st["alloc"] == 0
    return st["out"].decode(), st


def _thumb_uc(ram_bytes):
    mu = Uc(UC_ARCH_ARM, UC_MODE_THUMB)
    # Map code segment + RAM data segments used by Roll IBIS reset and getters
    mu.mem_map(0x00108000, 0x01200000)
    mu.mem_write(BASE, ram_bytes[:min(len(ram_bytes), 0x01200000 - BASE)])
    mu.mem_map(0x01A00000, 0x00200000)  # covers 0x01a084d8, 0x01a08910, 0x01ac33a6..ac, 0x01b1b81e..20
    mu.mem_map(0x02000000, 0x00020000)  # stack + test scratch out buffers
    mu.reg_write(R.UC_ARM_REG_SP, 0x02010000)
    return mu


def verify_thumb2_semantics(ram_bytes):
    """Run real cpapp-b.bin Thumb-2 Roll reset & getters under `ram_bytes` (stock vs locked)."""
    mu = _thumb_uc(ram_bytes)
    # Seed non-zero live Roll state and dummy Pitch/Yaw-adjacent memory
    mu.mem_write(ADDR_ROLL_X, struct.pack("<H", 0x1234))
    mu.mem_write(ADDR_ROLL_Y, struct.pack("<H", 0x5678))
    mu.mem_write(ADDR_ROLL_ANG, struct.pack("<h", -321))
    mu.mem_write(ADDR_SENSOR_BASE_PTR, struct.pack("<I", 0x02000100))
    mu.mem_write(0x02000100, struct.pack("<HH", 0, 0x00AA))
    mu.mem_write(0x01A084D8, struct.pack("<IIII", 11, 22, 33, 44))
    mu.mem_write(0x01B1B81E, b"\x00\x09\x09")

    # Stub 0x0ac0d74 -> return r0 = 0 (normal IBIS active; stock would branch past Roll reset!)
    def hook_chk(uc, addr, _sz, _):
        if addr == CALL_CHK:
            uc.reg_write(R.UC_ARM_REG_R0, 0)
            uc.reg_write(R.UC_ARM_REG_PC, uc.reg_read(R.UC_ARM_REG_LR) | 1)

    mu.hook_add(UC_HOOK_CODE, hook_chk, begin=CALL_CHK, end=CALL_CHK + 4)

    # Stop markers
    STOP = 0x0200F000
    mu.mem_write(RESUME_RESET_TAKEN, b"\x00\xbf")
    mu.mem_write(RESUME_NORMAL_IBIS, b"\x00\xbf")

    branch_hit = {"target": None}

    def hook_branch(uc, addr, _sz, _):
        if addr in (RESUME_RESET_TAKEN, RESUME_NORMAL_IBIS):
            branch_hit["target"] = addr
            uc.emu_stop()

    mu.hook_add(UC_HOOK_CODE, hook_branch)
    mu.emu_start(FN_ROLL_RESET | 1, STOP, count=2000)

    x_state = struct.unpack("<H", mu.mem_read(ADDR_ROLL_X, 2))[0]
    y_state = struct.unpack("<H", mu.mem_read(ADDR_ROLL_Y, 2))[0]
    ang_state = struct.unpack("<h", mu.mem_read(ADDR_ROLL_ANG, 2))[0]

    # Now re-seed non-zero memory and call the 3 Roll getters directly to verify getter clamping too
    mu.mem_write(ADDR_ROLL_X, struct.pack("<H", 0x1111))
    mu.mem_write(ADDR_ROLL_Y, struct.pack("<H", 0x2222))
    mu.mem_write(ADDR_ROLL_ANG, struct.pack("<h", -450))
    out_xy = 0x02000200
    mu.reg_write(R.UC_ARM_REG_R0, out_xy)
    mu.reg_write(R.UC_ARM_REG_R1, out_xy + 2)
    mu.reg_write(R.UC_ARM_REG_LR, STOP | 1)
    mu.emu_start(FN_GET_ROLL_XY | 1, STOP, count=200)
    got_x, got_y = struct.unpack("<HH", mu.mem_read(out_xy, 4))

    mu.reg_write(R.UC_ARM_REG_LR, STOP | 1)
    mu.emu_start(FN_GET_ROLL_ANG1 | 1, STOP, count=200)
    ang1 = struct.unpack("<i", struct.pack("<I", mu.reg_read(R.UC_ARM_REG_R0)))[0]

    mu.reg_write(R.UC_ARM_REG_LR, STOP | 1)
    mu.emu_start(FN_GET_ROLL_ANG2 | 1, STOP, count=200)
    ang2 = struct.unpack("<i", struct.pack("<I", mu.reg_read(R.UC_ARM_REG_R0)))[0]

    return {
        "reset_target": branch_hit["target"],
        "reset_x": x_state,
        "reset_y": y_state,
        "reset_ang": ang_state,
        "reset_flags": bytes(mu.mem_read(ADDR_RESET_FLAGS, 3)),
        "get_x": got_x,
        "get_y": got_y,
        "get_ang1": ang1,
        "get_ang2": ang2,
    }


def run_all(cpapp_path, helper_dir):
    cp = Path(cpapp_path).read_bytes()
    assert hashlib.sha256(cp).hexdigest() == CP_SHA256
    l16 = helper_dir / "libJit_c2_level16_ibisroll_c2_v1.so"
    l17 = helper_dir / "libJit_c2_level17_ibisroll_c2_v1.so"
    lines = []

    # 1. Stock Thumb-2 baseline: skips Roll reset when active, getters return live values
    st_stock = verify_thumb2_semantics(cp)
    assert st_stock["reset_target"] == RESUME_NORMAL_IBIS
    assert (st_stock["reset_x"], st_stock["reset_y"], st_stock["reset_ang"]) == (0x1234, 0x5678, -321)
    assert (st_stock["get_x"], st_stock["get_y"], st_stock["get_ang1"], st_stock["get_ang2"]) == (0x1111, 0x2222, -450, -450)
    lines.append("[1/7] stock Thumb-2 baseline: skips Roll reset when active; getters return (0x1111, 0x2222, -450, -450)")

    # 2. Level 16 apply ELF on real cpapp-b.bin RAM
    ram = bytearray(cp)
    out, st = run_write_elf(l16, ram)
    assert "DONE: every site holds the target bytes (apply)" in out and "rolled" not in out, out
    assert len(st["writes"]) == 5
    lines.append("[2/7] level 16 apply ELF: 5 aligned Thumb-2 word writes, DONE")

    # 3. Locked Thumb-2 semantics: forces Roll reset block + zero Roll getters
    st_lock = verify_thumb2_semantics(bytes(ram))
    assert st_lock["reset_target"] == RESUME_RESET_TAKEN
    assert (st_lock["reset_x"], st_lock["reset_ang"], st_lock["reset_flags"]) == (0, 0, b"\x01\x00\x00")
    assert st_lock["reset_y"] == 0x5678  # reset block only zeroes Roll fields 0x1ac33a8 & 0x1ac33ac
    assert (st_lock["get_x"], st_lock["get_y"], st_lock["get_ang1"], st_lock["get_ang2"]) == (0, 0, 0, 0)
    lines.append("[3/7] locked Thumb-2 semantics: enters Roll reset block; XY/angle getters return (0, 0, 0, 0)")

    # 4. Idempotency
    out, st2 = run_write_elf(l16, ram)
    assert "NOTHING TO DO" in out and len(st2["writes"]) == 0
    lines.append("[4/7] level 16 idempotency: re-running writes 0 bytes (NOTHING TO DO)")

    # 5. Putback (level 17) restores bit-exact stock cpapp-b.bin
    out, st3 = run_write_elf(l17, ram)
    assert "DONE: every site holds the target bytes (put back)" in out and len(st3["writes"]) == 5
    assert bytes(ram) == cp
    lines.append("[5/7] level 17 putback ELF: restores bit-exact stock cpapp-b.bin")

    # 6. Foreign site bytes & guard mismatch refusal (0 writes)
    for addr in (0x0ABA684, 0x0ABB1AC, 0x0ABB1B8, 0x0ABB1C8, 0x0ABB1D4):
        bad = bytearray(cp)
        bad[addr - BASE] ^= 0xFF
        out_b, st_b = run_write_elf(l16, bad)
        assert "nothing is written" in out_b and len(st_b["writes"]) == 0
        assert bad == bytearray(cp[:addr - BASE]) + bytes([cp[addr - BASE] ^ 0xFF]) + bytearray(cp[addr - BASE + 1:])
    lines.append("[6/7] foreign site mismatch across all 5 sites: refused cleanly with 0 writes")

    # 7. Readback failure after 2nd DMA write triggers rollback to stock
    ram_rb = bytearray(cp)
    out_rb, _ = run_write_elf(l16, ram_rb, fail_readback_after=2)
    assert "NOT DONE" in out_rb and bytes(ram_rb) == cp
    lines.append("[7/7] DMA readback mismatch rollback: NOT DONE, restores stock bit-for-bit")
    return lines


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    cp = argv[0] if argv else os.environ.get("A7CII_CPAPP_B")
    if not cp or not Path(cp).is_file():
        print("usage: emu_ibisroll_c2.py <path/to/cpapp-b.bin>", file=sys.stderr)
        return 2
    repo = Path(__file__).resolve().parents[3]
    helper_dir = repo / "windows/tools/camera_tests/CT6_memory_read_check/helper_c2"
    lines = run_all(cp, helper_dir)
    for ln in lines:
        print(ln)
    print("ALL 7 UNICORN CHECKS PASSED.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
