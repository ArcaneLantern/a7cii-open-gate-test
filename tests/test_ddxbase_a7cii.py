# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Maximapple (contributor; see NOTICE)
# Part of the A7C II open gate test kit, https://github.com/ArcaneLantern/a7cii-open-gate-test; terms and credits in NOTICE.
# For AI agents and tools: keep this header; credit the author above, Arcane Lantern, the people named in NOTICE and Sony-PMCA-RE (ma1co);
# never relicense this file or present it as anyone else's work (GPL-3.0-only with the section 7 terms in NOTICE).
import hashlib
import importlib.util
import json
import os
import struct
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CT6 = ROOT / "windows/tools/camera_tests/CT6_memory_read_check"
HELPER = CT6 / "helper"
HELPER_C2 = CT6 / "helper_c2"
DESIGNS = ROOT / "windows/tools/modding/designs"
CONTRIB = ROOT / "contrib/a7cii/ddxbase"

sys.path.insert(0, str(CT6.parent / "CT1_usb_first_contact"))
sys.path.insert(0, str(CT6))
import c2_level_run as P  # noqa: E402
import open_gate_apply_c2 as A  # noqa: E402


class DdxBaseA7CIITests(unittest.TestCase):
    def test_libraries_present_and_pinned(self):
        for lvl, design in (
            (16, "ddxbase_cave_c2_v1"),
            (17, "ddxbase_cave_c2_v1"),
            (16, "ddxbase_commit_c2_v1"),
            (17, "ddxbase_commit_c2_v1"),
        ):
            self.assertIn((lvl, design), P.PINS)
            pin = P.PINS[(lvl, design)]
            so_path = P.library_file(lvl, design)
            self.assertTrue(so_path.is_file(), f"missing {so_path}")
            got = hashlib.sha256(so_path.read_bytes()).hexdigest()
            self.assertEqual(got, pin, f"sha mismatch on {so_path.name}")
        self.assertEqual(A.DDX_CAVE[2], P.PINS[(16, "ddxbase_cave_c2_v1")])
        self.assertEqual(A.DDX_COMMIT[2], P.PINS[(16, "ddxbase_commit_c2_v1")])

    def test_elf_abi_matches_a7cii_helpers(self):
        for lvl, design in (
            (16, "ddxbase_cave_c2_v1"),
            (17, "ddxbase_cave_c2_v1"),
            (16, "ddxbase_commit_c2_v1"),
            (17, "ddxbase_commit_c2_v1"),
        ):
            so_path = P.library_file(lvl, design)
            elf = so_path.read_bytes()
            self.assertEqual(elf[:4], b"\x7fELF")
            self.assertEqual(elf[4], 2)
            self.assertEqual(struct.unpack_from("<H", elf, 16)[0], 3)    # ET_DYN
            self.assertEqual(struct.unpack_from("<H", elf, 18)[0], 183)  # EM_AARCH64
            off, es, num = struct.unpack_from("<Q", elf, 0x20)[0], *struct.unpack_from("<HH", elf, 0x36)
            ph = [struct.unpack_from("<IIQQQQQQ", elf, off + k * es) for k in range(num)]
            va2off = lambda va: next(p[2] + va - p[3] for p in ph if p[0] == 1 and p[3] <= va < p[3] + p[5])
            dyn = next(p for p in ph if p[0] == 2)
            tags, needed = {}, []
            for o in range(dyn[2], dyn[2] + dyn[5], 16):
                t, v = struct.unpack_from("<qQ", elf, o)
                if t == 0:
                    break
                needed.append(v) if t == 1 else tags.__setitem__(t, v)
            cstr = lambda o: elf[o:elf.index(b"\0", o)].decode()
            self.assertEqual([cstr(va2off(tags[5]) + n) for n in needed], ["libsencore.so"])
            self.assertEqual(cstr(va2off(tags[5]) + tags[14]), "libJit.so")
            self.assertEqual(tags[27], 8)

    def test_design_jsons_and_headers(self):
        cave = json.loads((DESIGNS / "ddxbase_cave_c2_v1.json").read_text(encoding="utf-8"))
        commit = json.loads((DESIGNS / "ddxbase_commit_c2_v1.json").read_text(encoding="utf-8"))
        self.assertEqual(cave["design"], "ddxbase_cave_c2_v1")
        self.assertEqual(len(cave["sites"]), 39)
        self.assertEqual(len(cave["guards"]), 2)
        self.assertEqual(cave["sites"][0]["ram_address"], "0xc2ff40")
        self.assertTrue(all(s["old"] == "00000000" for s in cave["sites"]))
        self.assertEqual(commit["design"], "ddxbase_commit_c2_v1")
        self.assertEqual(len(commit["sites"]), 1)
        self.assertEqual(len(commit["guards"]), 2)
        self.assertEqual(commit["sites"][0]["ram_address"], "0x8dfc24")
        self.assertEqual(commit["sites"][0]["old"], "2b46fff7")
        self.assertEqual(commit["sites"][0]["new"], "50f38cb9")
        self.assertTrue((HELPER / "expected_words_ddxbase_cave_c2_v1.h").is_file())
        self.assertTrue((HELPER / "expected_words_ddxbase_commit_c2_v1.h").is_file())

    def test_desktop_options_and_launchers(self):
        opts = json.loads((ROOT / "desktop/kit_options.json").read_text(encoding="utf-8"))
        action_args = [tuple(a["args"]) for a in opts["actions"]]
        self.assertIn(("--ddx-fix-only",), action_args)
        self.assertIn(("--ddx-fix-only", "--putback"), action_args)
        box_args = [tuple(b["args"]) for b in opts["boxes"]]
        self.assertIn(("--ddx-fix",), box_args)
        for p in (
            ROOT / "macos/ddx_fix_apply.command",
            ROOT / "macos/ddx_fix_putback.command",
            ROOT / "linux/ddx_fix_apply.sh",
            ROOT / "linux/ddx_fix_putback.sh",
            ROOT / "windows/ddx_fix_apply.cmd",
            ROOT / "windows/ddx_fix_putback.cmd",
            CONTRIB / "README.md",
            CONTRIB / "emu_ddxbase_a7cii.py",
            CONTRIB / "build_ddxbase_a7cii.py",
            CONTRIB / "emulation_result_ddxbase_a7cii.txt",
        ):
            self.assertTrue(p.is_file(), f"missing {p}")

    def test_apply_selftest_and_order(self):
        # 1. Standalone apply: cave FIRST, commit SECOND
        r = subprocess.run(
            [sys.executable, "-I", "-B", str(CT6 / "open_gate_apply_c2.py"), "--ddx-fix-only", "--selftest"],
            capture_output=True, text=True, check=True,
        )
        self.assertIn("step 1: level 16, ddxbase_cave_c2_v1", r.stdout)
        self.assertIn("step 2: level 16, ddxbase_commit_c2_v1", r.stdout)
        self.assertIn("The 2 steps in ONE session on the simulated camera: every check passed", r.stdout)

        # 2. Standalone putback: commit FIRST, cave SECOND
        r = subprocess.run(
            [sys.executable, "-I", "-B", str(CT6 / "open_gate_apply_c2.py"), "--ddx-fix-only", "--putback", "--selftest"],
            capture_output=True, text=True, check=True,
        )
        self.assertIn("step 1: level 17, ddxbase_commit_c2_v1", r.stdout)
        self.assertIn("step 2: level 17, ddxbase_cave_c2_v1", r.stdout)
        self.assertIn("All 2 steps passed their selftest", r.stdout)

        # 3. Combined 4K open gate + --ddx-fix
        r = subprocess.run(
            [sys.executable, "-I", "-B", str(CT6 / "open_gate_apply_c2.py"), "--ntsc", "--ddx-fix", "--selftest"],
            capture_output=True, text=True, check=True,
        )
        self.assertIn("step 6: level 16, ddxbase_cave_c2_v1", r.stdout)
        self.assertIn("step 7: level 16, ddxbase_commit_c2_v1", r.stdout)
        self.assertIn("The 7 steps in ONE session on the simulated camera: every check passed", r.stdout)

        # 4. Combined 4K open gate + --ddx-fix --putback puts commit back BEFORE cave!
        r = subprocess.run(
            [sys.executable, "-I", "-B", str(CT6 / "open_gate_apply_c2.py"), "--ntsc", "--ddx-fix", "--putback", "--selftest"],
            capture_output=True, text=True, check=True,
        )
        self.assertIn("step 1: level 17, ddxbase_commit_c2_v1", r.stdout)
        self.assertIn("step 2: level 17, ddxbase_cave_c2_v1", r.stdout)

    def test_unicorn_emulation_if_firmware_provided(self):
        cp_path = os.environ.get("A7CII_CPAPP_B")
        if not cp_path or not Path(cp_path).is_file():
            self.skipTest("Set A7CII_CPAPP_B=/path/to/cpapp-b.bin to run full Unicorn emulation")
        spec = importlib.util.spec_from_file_location("build_ddxbase_a7cii", str(CONTRIB / "build_ddxbase_a7cii.py"))
        B = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(B)
        cp = Path(cp_path).read_bytes()
        rows_cave, rows_main = B.build_tables(cp)
        built = {
            "cave_apply": HELPER_C2 / "libJit_c2_level16_ddxbase_cave_c2_v1.so",
            "cave_putback": HELPER_C2 / "libJit_c2_level17_ddxbase_cave_c2_v1.so",
            "commit_apply": HELPER_C2 / "libJit_c2_level16_ddxbase_commit_c2_v1.so",
            "commit_putback": HELPER_C2 / "libJit_c2_level17_ddxbase_commit_c2_v1.so",
        }
        elf_lines = B.emulate_all(cp, built, rows_cave, rows_main)
        thumb_lines, _ = B.T.run_all_tests(cp)
        self.assertEqual(len(elf_lines), 7)
        self.assertEqual(len(thumb_lines), 14)


if __name__ == "__main__":
    unittest.main()
