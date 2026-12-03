@echo off
set "VERSION=1.0"
title A7C II put back higher bitrates - kit %VERSION%
rem Sony A7C II (firmware 2.01): put higher bitrates (hbr_c2_v1) back to stock.
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Python environment missing: run setup.cmd first.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -I -B "tools\camera_tests\CT6_memory_read_check\open_gate_apply_c2.py" --hbr-putback %*
echo.
pause
