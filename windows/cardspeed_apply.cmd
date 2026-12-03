@echo off
rem SPDX-License-Identifier: GPL-3.0-only. Copyright (C) 2026 Maximapple (contributor; see NOTICE)
set "VERSION=1.1"
title A7C II card-speed check off - kit %VERSION%
rem Sony A7C II (firmware 2.01): card-speed check off for movie recording (cardspeed_c2_v1: 2 NOPs in libmpr.so RateCheck::GetMediaTransferRateInh).
rem OFFLINE-EMULATED ONLY - NOT YET RUN ON PHYSICAL A7C II HARDWARE (port of hardware-proven ZV-E1 #32 / FX30 step).
rem Writes TEMPORARY bytes into libmpr.so in RAM (not firmware, not settings). Independent of open-gate states.
rem Risk: if a card cannot keep up, recording stops and the clip can be lost. Put back with cardspeed_putback.cmd or a 10-second cold boot.
cd /d "%~dp0"
echo ==== A7C II card-speed check off (cardspeed_c2_v1), kit %VERSION% ====
echo A7C II open gate test kit %VERSION% (build bd37771995275bc46bb0bc73f8932905) - Copyright (C) 2026 Arcane Lantern, https://github.com/ArcaneLantern
echo GPL-3.0-only with additional terms (see NOTICE). No warranty: patching a camera is at your own risk.
if not exist ".venv\Scripts\python.exe" (
  echo Python environment missing: run setup.cmd first.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -I -B "tools\camera_tests\CT6_memory_read_check\open_gate_apply_c2.py" --cardspeed-only %*
echo.
pause
