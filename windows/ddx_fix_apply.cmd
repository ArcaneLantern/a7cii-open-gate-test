@echo off
rem SPDX-License-Identifier: GPL-3.0-only. Copyright (C) 2026 Maximapple (contributor; see NOTICE)
set "VERSION=1.1"
title A7C II open-gate dead/hot-pixel fix - kit %VERSION%
rem Sony A7C II (firmware 2.01): open-gate dead/hot-pixel fix (ddxbase_a7cii_v1, Issue #12).
rem OFFLINE-EMULATED ONLY - NOT YET RUN ON PHYSICAL A7C II HARDWARE (same mechanism hardware-proven on ZV-E1 2.02).
rem Writes TEMPORARY bytes into coprocessor RAM (2 atomic steps: cave at 0xc2ff40, then single commit word at 0x8dfc24).
rem Put back with ddx_fix_putback.cmd or a 10-second cold boot (battery out).
cd /d "%~dp0"
echo ==== A7C II open-gate dead/hot-pixel fix, kit %VERSION% ====
echo A7C II open gate test kit %VERSION% (build bd37771995275bc46bb0bc73f8932905) - Copyright (C) 2026 Arcane Lantern, https://github.com/ArcaneLantern
echo GPL-3.0-only with additional terms (see NOTICE). No warranty: patching a camera is at your own risk.
if not exist ".venv\Scripts\python.exe" (
  echo Python environment missing: run setup.cmd first.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -I -B "tools\camera_tests\CT6_memory_read_check\open_gate_apply_c2.py" --ddx-fix-only %*
echo.
pause
