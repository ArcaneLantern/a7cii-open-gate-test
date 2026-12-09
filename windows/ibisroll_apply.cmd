@echo off
rem SPDX-License-Identifier: GPL-3.0-only. Copyright (C) 2026 Maximapple (contributor; see NOTICE)
set "VERSION=1.1"
title A7C II IBIS Roll Lock - kit %VERSION%
rem Sony A7C II (firmware 2.01): 4-Axis Anamorphic IBIS Roll Lock (ibisroll_c2_v1).
rem OFFLINE-EMULATED ONLY - NOT YET RUN ON PHYSICAL A7C II HARDWARE (same mechanism hardware-proven on ZV-E1 / FX3).
rem Writes TEMPORARY bytes into coprocessor RAM (1 atomic step: 5 words in cpapp-b.bin).
rem Put back with ibisroll_putback.cmd or a 10-second cold boot (battery out).
cd /d "%~dp0"
echo ==== A7C II 4-Axis Anamorphic IBIS Roll Lock (ibisroll_c2_v1), kit %VERSION% ====
echo A7C II open gate test kit %VERSION% (build bd37771995275bc46bb0bc73f8932905) - Copyright (C) 2026 Arcane Lantern, https://github.com/ArcaneLantern
echo GPL-3.0-only with additional terms (see NOTICE). No warranty: patching a camera is at your own risk.
if not exist ".venv\Scripts\python.exe" (
  echo Python environment missing: run setup.cmd first.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -I -B "tools\camera_tests\CT6_memory_read_check\open_gate_apply_c2.py" --ibisroll-only %*
echo.
pause
