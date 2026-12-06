@echo off
set "VERSION=1.0"
title A7C II third-party battery %% - kit %VERSION%
rem Sony A7C II (firmware 2.01): Third-party battery % display & caution suppression (battpct_c2_v1).
rem OFFLINE-EMULATED ONLY - NOT YET RUN ON PHYSICAL A7C II HARDWARE.
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Python environment missing: run setup.cmd first.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -I -B "tools\camera_tests\CT6_memory_read_check\open_gate_apply_c2.py" --battpct-only %*
echo.
pause
