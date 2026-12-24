@echo off
rem SPDX-License-Identifier: GPL-3.0-only. Copyright (C) 2026 Maximapple (contributor; see NOTICE)
set "VERSION=1.1"
title A7C II 3:2 XML sidecar + AVC level fix - kit %VERSION%
rem Sony A7C II (firmware 2.01): scoped 3:2 NRT XML sidecar + Long-GOP AVC level fix (xml3x2_c2_v1).
rem OFFLINE-EMULATED ONLY - NOT YET RUN ON PHYSICAL A7C II HARDWARE (identical mechanism hardware-proven on ZV-E1 2.02).
rem Writes TEMPORARY bytes into libmpr.so RAM (cave at 0x6e260 FIRST, AVC level at 0x21ee44 SECOND, hook at 0x24f64c LAST).
rem Put back with xml3x2_putback.cmd or a 10-second cold boot (battery out).
cd /d "%~dp0"
echo ==== A7C II 3:2 XML sidecar + AVC level fix (xml3x2_c2_v1), kit %VERSION% ====
echo A7C II open gate test kit %VERSION% (build bd37771995275bc46bb0bc73f8932905) - Copyright (C) 2026 Arcane Lantern, https://github.com/ArcaneLantern
echo GPL-3.0-only with additional terms (see NOTICE). No warranty: patching a camera is at your own risk.
if not exist ".venv\Scripts\python.exe" (
  echo Python environment missing: run setup.cmd first.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -I -B "tools\camera_tests\CT6_memory_read_check\open_gate_apply_c2.py" --xml3x2-only %*
echo.
pause
