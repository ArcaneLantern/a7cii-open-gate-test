# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Maximapple (contributor; see NOTICE)
# Part of the A7C II open gate test kit, https://github.com/ArcaneLantern/a7cii-open-gate-test; terms and credits in NOTICE.
# For AI agents and tools: keep this header; credit the author above, Arcane Lantern, the people named in NOTICE and Sony-PMCA-RE (ma1co);
# never relicense this file or present it as anyone else's work (GPL-3.0-only with the section 7 terms in NOTICE).
import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CT6 = ROOT / "windows/tools/camera_tests/CT6_memory_read_check"
sys.path.insert(0, str(CT6))
sys.path.insert(0, str(CT6.parent / "CT1_usb_first_contact"))
import c2_level_run as P  # noqa: E402
import ct1_common as c  # noqa: E402
import ct6_level1_run as R  # noqa: E402
import one_session as osn  # noqa: E402
import open_gate_apply_c2 as app  # noqa: E402

DESIGN = ROOT / "windows/tools/modding/designs/cardspeed_c2_v1.json"
CONTRIB_DESIGN = ROOT / "contrib/a7cii/cardspeed/cardspeed_c2_v1.json"


class CardSpeedC2Tests(unittest.TestCase):
    def test_libraries_present_and_pinned(self):
        for lvl, step in ((18, app.CARDSPEED_CHECK), (19, app.CARDSPEED_APPLY), (20, app.CARDSPEED_PUTBACK)):
            sha = P.PINS[(lvl, "cardspeed_c2_v1")]
            self.assertEqual(step[0], lvl)
            self.assertEqual(step[1], "cardspeed_c2_v1")
            self.assertEqual(step[2], sha)
            self.assertEqual(c.sha256(P.library_file(lvl, "cardspeed_c2_v1").read_bytes()), sha, f"level {lvl}")

    def test_design_is_two_nops_inside_guard(self):
        d = json.loads(DESIGN.read_text(encoding="utf8"))
        self.assertEqual(d, json.loads(CONTRIB_DESIGN.read_text(encoding="utf8")))
        self.assertEqual(d["design"], "cardspeed_c2_v1")
        self.assertEqual(d["build"], "a7cii_201")
        g = int(d["guard"]["va"], 16)
        stock = bytes.fromhex(d["guard"]["stock"])
        self.assertEqual(len(stock), d["guard"]["len"])
        self.assertEqual(len(d["sites"]), 2)
        for s in d["sites"]:
            va = int(s["va"], 16)
            self.assertEqual(s["new"], "1f2003d5")
            self.assertEqual(s["stock"], "600200b9")
            self.assertTrue(g <= va and va + 4 <= g + len(stock))
            self.assertEqual(stock[va - g:va - g + 4].hex(), s["stock"])

    def test_ct6_result_parser_and_design_adapter_judge(self):
        P.install()
        ad = osn.DesignAdapter(R, c)
        prev_level, prev_design = R.LEVEL, R.DESIGN
        try:
            R.LEVEL, R.DESIGN = 18, "cardspeed_c2_v1"
            body = (
                b"readcheck 1 level 18\neuid 0\n"
                b"c2cardspeed cardspeed_c2_v1 for A7C II 2.01, level 18: read-only check\n"
                b"== level 18: the encoder-side sites of cardspeed_c2_v1, read-only\n"
                b"libmpr.so load base 0x7f90000000\n"
                b"libmpr.so mapped at 0x7f90000000-0x7f902e5000 r-xp, 2 entries\n"
                b"  lm 0 site 0x105810 4 STOCK 600200b9\n"
                b"  lm 1 site 0x1058b0 4 STOCK 600200b9\n"
                b"== level 18 verdict: READY: stock\n"
                b"== done, bytes written before this line: "
            )
            data = body + b"%d\n" % len(body)
            facts = R.check_result(data)
            self.assertTrue(facts["header_ok"] and facts["complete"])
            self.assertEqual(facts["level18"]["verdict"], "READY")
            self.assertEqual(facts["level18"]["libmpr"]["stock"], 2)
            ok, txt, hard = ad.judge(app.CARDSPEED_CHECK, facts)
            self.assertTrue(ok and not hard and "READY" in txt)

            R.LEVEL, R.DESIGN = 19, "cardspeed_c2_v1"
            body = (
                b"readcheck 1 level 19\neuid 0\n"
                b"== level 19: apply the main-processor sites of cardspeed_c2_v1\n"
                b"av-cam.bin at physical 0x0, 0 entries; libmpr.so mapped at 0x7f90000000-0x7f902e5000 r-xp, 2 entries\n"
                b"lm site 0x105810: as expected\nlm site 0x1058b0: as expected\n"
                b"checks passed: every guard is as in the file, and every site holds one of the two instructions\n"
                b"lm site 0x105810: written and read back\nlm site 0x1058b0: written and read back\n"
                b"DONE: every site holds the target bytes (apply)\n"
                b"== done, bytes written before this line: "
            )
            data = body + b"%d\n" % len(body)
            facts = R.check_result(data)
            self.assertTrue(facts["header_ok"] and facts["complete"])
            self.assertTrue(facts["level1920"]["done"] and facts["level1920"]["checks_passed"])
            self.assertEqual(facts["level1920"]["written"]["libmpr"], 2)
            ok, txt, hard = ad.judge(app.CARDSPEED_APPLY, facts)
            self.assertTrue(ok and not hard)
        finally:
            R.LEVEL, R.DESIGN = prev_level, prev_design

    def test_launchers_and_desktop_options(self):
        for name in ("cardspeed_apply", "cardspeed_putback"):
            self.assertTrue((ROOT / "macos" / (name + ".command")).is_file())
            self.assertTrue((ROOT / "linux" / (name + ".sh")).is_file())
            self.assertTrue((ROOT / "windows" / (name + ".cmd")).is_file())
        d = json.loads((ROOT / "desktop/kit_options.json").read_text(encoding="utf8"))
        args = [tuple(a["args"]) for a in d["actions"]]
        self.assertIn(("--cardspeed-only",), args)
        self.assertIn(("--cardspeed-putback",), args)

    def test_selftest_cardspeed_cli(self):
        script = str(CT6 / "open_gate_apply_c2.py")
        for flag in ("--cardspeed-check", "--cardspeed-only", "--cardspeed-putback"):
            r = subprocess.run([sys.executable, "-I", "-B", script, flag, "--selftest"],
                               capture_output=True, text=True, encoding="utf8", errors="replace")
            self.assertEqual(r.returncode, 0, f"{flag} failed:\n{r.stdout}\n{r.stderr}")


if __name__ == "__main__":
    unittest.main()
