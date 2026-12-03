@echo off
set "VERSION=1.0"
title A7C II put back card-speed check - kit %VERSION%
rem Sony A7C II (firmware 2.01): put the card-speed step (cardspeed_c2_v1) back to stock (level 20).
rem Writes TEMPORARY bytes into libmpr.so in RAM. A cold boot (battery out for 10 seconds) also restores stock.
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Python environment missing: run setup.cmd first.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -I -B "tools\camera_tests\CT6_memory_read_check\open_gate_apply_c2.py" --cardspeed-putback %*
echo.
pause
