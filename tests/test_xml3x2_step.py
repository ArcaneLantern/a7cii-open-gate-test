# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Maximapple (contributor; see NOTICE)
# Part of the A7C II open gate test kit, https://github.com/ArcaneLantern/a7cii-open-gate-test; terms and credits in NOTICE.
# For AI agents and tools: keep this header; credit the author above, Arcane Lantern, the people named in NOTICE and Sony-PMCA-RE (ma1co);
# never relicense this file or present it as anyone else's work (GPL-3.0-only with the section 7 terms in NOTICE).
import hashlib
import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CT6 = ROOT / "windows/tools/camera_tests/CT6_memory_read_check"
sys.path.insert(0, str(CT6))
import c2_level_run as P  # noqa: E402
import one_session as osn  # noqa: E402
import open_gate_apply_c2 as A  # noqa: E402

DESIGN_CONTRIB = ROOT / "contrib/a7cii/xml3x2/xml3x2_c2_v1.json"
DESIGN_MODDING = ROOT / "windows/tools/modding/designs/xml3x2_c2_v1.json"


class Xml3x2StepA7CII(unittest.TestCase):
    def test_libraries_are_present_and_pinned(self):
        for lvl, step in ((36, A.XML3X2_CHECK), (37, A.XML3X2), (38, A.XML3X2_PB)):
            sha = P.PINS[(lvl, "xml3x2_c2_v1")]
            self.assertEqual(step[0], lvl)
            self.assertEqual(step[1], "xml3x2_c2_v1")
            self.assertEqual(step[2], sha)
            lib = P.library_file(lvl, "xml3x2_c2_v1")
            self.assertEqual(hashlib.sha256(lib.read_bytes()).hexdigest(), sha)

    def test_putback_reverses_xml3x2_first(self):
        pb = A.putback_steps([A.DMM, A.PIC, A.OUT_2560, A.ENC_HS_S_META, A.LCD_32, A.XML3X2])
        self.assertEqual(pb[0][0], 38)
        self.assertEqual(pb[0][1], "xml3x2_c2_v1")

    def test_design_jsons_match_and_do_not_overlap_ogfile_in_libmpr(self):
        c_text = DESIGN_CONTRIB.read_text(encoding="utf8")
        m_text = DESIGN_MODDING.read_text(encoding="utf8")
        self.assertEqual(c_text, m_text)
        d = json.loads(c_text)
        spans = [(int(p["file_off"], 16), len(p["old"]) // 2) for p in d["patches"]]
        designs_dir = ROOT / "windows/tools/modding/designs"
        for f in sorted(designs_dir.glob("ogfile*.json")):
            for p in json.loads(f.read_text(encoding="utf8")).get("patches", []):
                if p.get("binary") == "libmpr.so":
                    a, n = int(p["file_off"], 16), len(p["old"]) // 2
                    self.assertFalse(any(a < s + m and s < a + n for s, m in spans), "%s overlaps at %#x" % (f.name, a))

    def test_level36_verdict_judge(self):
        ad = osn.DesignAdapter(P.R, None)
        for v, want in (("READY", True), ("APPLIED", True), ("NOT READY", False)):
            ok, _, _ = ad.judge(A.XML3X2_CHECK, {"complete": True, "level3638": {"verdict": v}})
            self.assertEqual(ok, want)

    def test_launchers_and_kit_options(self):
        for name in ("xml3x2_apply", "xml3x2_putback"):
            self.assertTrue((ROOT / "macos" / (name + ".command")).is_file(), name)
            self.assertTrue((ROOT / "windows" / (name + ".cmd")).is_file(), name)
            self.assertTrue((ROOT / "linux" / (name + ".sh")).is_file(), name)
        ko = json.loads((ROOT / "desktop/kit_options.json").read_text(encoding="utf8"))
        self.assertIn("--xml3x2", ko["extra"])
        action_args = [tuple(a["args"]) for a in ko["actions"]]
        for want in (("--xml3x2-check",), ("--xml3x2-only",), ("--xml3x2-putback",)):
            self.assertIn(want, action_args)

    def test_source_and_emulation_log_present(self):
        base = ROOT / "contrib/a7cii/xml3x2"
        for name in ("build_xml3x2.py", "xml3x2_c2_v1.json", "emulation_result_xml3x2.txt", "README.md"):
            self.assertTrue((base / name).is_file(), name)

    def test_cli_selftest_and_dry_run(self):
        for argv in (
            ["--xml3x2-check", "--dry-run"],
            ["--xml3x2-only", "--selftest"],
            ["--xml3x2-putback", "--selftest"],
            ["--ntsc", "--xml3x2", "--dry-run"],
            ["--real57", "--pal", "--xml3x2", "--putback", "--dry-run"],
        ):
            r = subprocess.run([sys.executable, "-I", "-B", str(CT6 / "open_gate_apply_c2.py")] + argv, capture_output=True, text=True, encoding="utf8", errors="replace")
            self.assertEqual(r.returncode, 0, "%s failed:\n%s\n%s" % (argv, r.stdout, r.stderr))


if __name__ == "__main__":
    unittest.main()
