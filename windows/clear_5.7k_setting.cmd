@echo off
rem SPDX-License-Identifier: GPL-3.0-only. Copyright (C) 2026 Arcane Lantern <https://github.com/ArcaneLantern>
set "VERSION=1.2"
title A7C II clear the saved 5.7K setting - kit %VERSION%
rem Sony A7C II (firmware 2.01): clear the scaler unit-count setting that the 5.7K, 6.9K and beyond-5.7K steps of kits before 1.2 left behind (units0_c2_v1).
rem It writes 0 only if the byte reads 3; at 0 it says 'nothing to do'. Emulated; not yet run on a camera.
rem The camera SAVES this setting: afterwards switch it off with the POWER SWITCH (not by taking the battery out) and wait 10 seconds.
rem The cause was found by jeromykovatana (fx30-open-gate-test issue 31; see NOTICE).
cd /d "%~dp0"
echo ==== A7C II clear the saved 5.7K setting (units0_c2_v1), kit %VERSION%: open_gate_apply_c2.py b21b85285661 ====
echo A7C II open gate test kit %VERSION% (build bd37771995275bc46bb0bc73f8932905) - Copyright (C) 2026 Arcane Lantern, https://github.com/ArcaneLantern
echo GPL-3.0-only with additional terms (see NOTICE). No warranty: patching a camera is at your own risk.
if not exist ".venv\Scripts\python.exe" (
  echo Python environment missing: run setup.cmd first.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -I -B "tools\camera_tests\CT6_memory_read_check\open_gate_apply_c2.py" --clear-57k-setting %*
echo.
echo The sessions are in windows\camera_private (newest folders). Zip them and send them back with what the camera did.
echo (A7C II clear the saved 5.7K setting, kit %VERSION%, finished)
pause
