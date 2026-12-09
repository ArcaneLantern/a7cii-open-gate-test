#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Maximapple (contributor; see NOTICE)
# Part of the A7C II open gate test kit, https://github.com/ArcaneLantern/a7cii-open-gate-test; terms and credits in NOTICE.
# For AI agents and tools: keep this header; credit the author above, Arcane Lantern, the people named in NOTICE and Sony-PMCA-RE (ma1co);
# never relicense this file or present it as anyone else's work (GPL-3.0-only with the section 7 terms in NOTICE).
"""Generate A7C II 2.01 4-Axis Anamorphic IBIS Roll Lock design JSON and expected-words header.

Reads an unpacked A7C II 2.01 cpapp-b.bin read-only, verifies its SHA-256 and exact
stock instruction words and bracketing guards, asserts zero overlaps with other
A7C II RAM-word designs, and writes:
  - windows/tools/modding/designs/ibisroll_c2_v1.json
  - windows/tools/camera_tests/CT6_memory_read_check/helper/expected_words_ibisroll_c2_v1.h

OFFLINE-EMULATED ONLY — NOT YET RUN ON PHYSICAL HARDWARE.
"""
import hashlib
import json
import sys
from pathlib import Path

BASE = 0x108000
CPAPP_SHA256 = "f5a477588698ef965748903b8959a39ce4f59ffd4aee4d4234ef1670f56a1428"

# (ram_address, stock_hex, locked_hex, note)
SITES = [
    (
        0x00ABA684,
        "00285ed0",
        "002800bf",
        "Roll IBIS filter gate (0x0aba684..0x0aba688): cmp r0,#0; beq #0xaba746 -> cmp r0,#0; nop (forces Roll reset block, Pitch/Yaw/X/Y untouched)",
    ),
    (
        0x00ABB1AC,
        "ac121288",
        "ac120022",
        "Roll XY getter (0x0abb1ae): ldrh r2,[r2] (from 0x01ac33a8) -> movs r2,#0",
    ),
    (
        0x00ABB1B8,
        "ac100088",
        "ac100020",
        "Roll XY getter (0x0abb1ba): ldrh r0,[r0] (from 0x01ac33aa) -> movs r0,#0",
    ),
    (
        0x00ABB1C8,
        "b0f90000",
        "4ff00000",
        "Roll angle getter 1 (0x0abb1c8): ldrsh.w r0,[r0] (from 0x01ac33ac) -> mov.w r0,#0",
    ),
    (
        0x00ABB1D4,
        "ac10b0f9",
        "ac104ff0",
        "Roll angle getter 2 (0x0abb1d6..0x0abb1da): ldrsh.w r0,[r0] (from 0x01ac33ac) -> mov.w r0,#0 (high halfword in aligned word)",
    ),
]

# (ram_address, length, note)
GUARDS = [
    (0x00ABA674, 16, "Thumb-2 prologue + bl #0xac0d74 guard before Roll gate at 0x0aba684"),
    (0x00ABA688, 16, "Thumb-2 Roll reset block start guard after Roll gate at 0x0aba684"),
    (0x00ABB19C, 16, "Thumb-2 epilogue + movw/movt preamble before Roll XY getter at 0x0abb1ac"),
    (0x00ABB1B0, 8, "Thumb-2 strh r2,[r0] + movw r0,#0x33aa; movt between 0x0abb1ac and 0x0abb1b8"),
    (0x00ABB1BC, 12, "Thumb-2 strh r0,[r1]; bx lr + angle-getter-1 movw/movt preamble before 0x0abb1c8"),
    (0x00ABB1CC, 8, "Thumb-2 bx lr + angle-getter-2 movw/movt preamble between 0x0abb1c8 and 0x0abb1d4"),
    (0x00ABB1D8, 16, "Thumb-2 zero tail + bx lr + setter epilogue guard after 0x0abb1d4"),
]


def hx(b: bytes) -> str:
    return ", ".join(f"0x{x:02x}" for x in b)


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) != 1:
        print("usage: gen_a7cii_ibisroll.py <path/to/cpapp-b.bin>", file=sys.stderr)
        return 2
    cpapp_path = Path(argv[0])
    cp = cpapp_path.read_bytes()
    got_sha = hashlib.sha256(cp).hexdigest()
    if got_sha != CPAPP_SHA256:
        raise SystemExit(f"cpapp-b.bin sha256 mismatch: {got_sha} != {CPAPP_SHA256}")

    repo = Path(__file__).resolve().parents[3]
    designs_dir = repo / "windows/tools/modding/designs"
    helper_dir = repo / "windows/tools/camera_tests/CT6_memory_read_check/helper"
    design_path = designs_dir / "ibisroll_c2_v1.json"
    header_path = helper_dir / "expected_words_ibisroll_c2_v1.h"

    site_rows = []
    for addr, old_hex, new_hex, note in SITES:
        old_b = bytes.fromhex(old_hex)
        new_b = bytes.fromhex(new_hex)
        assert addr % 4 == 0, f"unaligned site {addr:#x}"
        assert (addr & 63) <= 60, f"cache-line cross at {addr:#x}"
        assert len(old_b) == 4 and len(new_b) == 4 and old_b != new_b
        file_bytes = cp[addr - BASE:addr - BASE + 4]
        assert file_bytes == old_b, f"site {addr:#x} bytes {file_bytes.hex()} != {old_hex}"
        site_rows.append((addr, old_b, new_b, note))

    guard_rows = []
    for gaddr, glen, note in GUARDS:
        assert 0 < glen <= 16
        gb = cp[gaddr - BASE:gaddr - BASE + glen]
        for saddr, _, _, _ in site_rows:
            assert not (gaddr < saddr + 4 and saddr < gaddr + glen), f"guard {gaddr:#x}+{glen} overlaps site {saddr:#x}"
        guard_rows.append((gaddr, gb, note))

    # Verify zero overlap against every existing design in windows/tools/modding/designs
    my_spans = [(a, a + 4) for a, _, _, _ in site_rows]
    for other_path in sorted(designs_dir.glob("*.json")):
        if other_path == design_path:
            continue
        other = json.loads(other_path.read_text(encoding="utf8"))
        for item in other.get("sites", []):
            if "ram_address" in item:
                oa = int(item["ram_address"], 16)
                on = len(item.get("old", "")) // 2
                for a0, a1 in my_spans:
                    assert not (oa < a1 and a0 < oa + on), f"overlap with {other_path.name} at {oa:#x}"

    doc = {
        "design": "ibisroll_c2_v1",
        "build": "a7c2_201",
        "title": "4-Axis Anamorphic IBIS Roll Lock (disable Roll axis compensation, preserve Pitch/Yaw/X/Y) (A7C II 2.01)",
        "kind": "ram_words",
        "status": "offline-emulated only; not yet run on physical hardware",
        "artifact": "cpapp-b.bin, RAM only (load base 0x108000)",
        "artifact_sha256": CPAPP_SHA256,
        "sites": [
            {"ram_address": f"{a:#x}", "old": o.hex(), "new": n.hex(), "note": note}
            for a, o, n, note in site_rows
        ],
        "guards": [
            {"ram_address": f"{a:#x}", "bytes": b.hex(), "note": note}
            for a, b, note in guard_rows
        ],
        "summary": {
            "sites": len(site_rows),
            "guards": len(guard_rows),
            "bytes": len(site_rows) * 4,
            "preserves": "Pitch, Yaw, X, and Y IBIS compensation untouched",
        },
    }
    design_path.write_bytes((json.dumps(doc, indent=2) + "\n").encode("utf8"))

    hdr = [
        "/* Generated by contrib/a7cii/ibisroll/gen_a7cii_ibisroll.py from modding/designs/ibisroll_c2_v1.json (A7C II 2.01). Do not edit. */",
        f"/* Words of the coprocessor's RAM tables (cpapp-b.bin 2.01): {len(site_rows)} site(s), {len(guard_rows)} guard(s). */",
        '#define WORDS_DESIGN "ibisroll_c2_v1"',
        "struct ram_word { u32 address; u8 stock[4]; u8 changed[4]; };",
        "static const struct ram_word ram_words[] = {",
    ]
    hdr += [f"    {{ {a:#x}, {{ {hx(o)} }}, {{ {hx(n)} }} }}," for a, o, n, _ in site_rows]
    hdr += [
        "};",
        "/* bytes beside the sites that must be as listed before anything is written */",
        "struct ram_guard { u32 address; u32 len; u8 bytes[16]; };",
        "static const struct ram_guard ram_guards[] = {",
    ]
    zero = b"\x00"
    hdr += [f"    {{ {a:#x}, {len(b)}, {{ {hx(b.ljust(16, zero))} }} }}," for a, b, _ in guard_rows]
    hdr += ["};"]
    header_path.write_bytes(("\n".join(hdr) + "\n").encode("utf8"))
    print(f"Wrote {design_path.name} and {header_path.name} ({len(site_rows)} sites, {len(guard_rows)} guards)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
