@echo off
rem SPDX-License-Identifier: GPL-3.0-only. Copyright (C) 2026 Arcane Lantern <https://github.com/ArcaneLantern>
set "VERSION=1.1"
title A7C II window - kit %VERSION%
echo ==== A7C II window, kit %VERSION% ====
echo A7C II open gate test kit %VERSION% (build bd37771995275bc46bb0bc73f8932905) - Copyright (C) 2026 Arcane Lantern, https://github.com/ArcaneLantern
echo GPL-3.0-only with additional terms (see NOTICE). No warranty: patching a camera is at your own risk.
rem The desktop window of this kit: the launchers' applies with buttons and boxes (desktop\README.md). Run setup.cmd first.
cd /d "%~dp0"
if not exist ".venv\Scripts\pythonw.exe" (
  echo Python environment missing: run setup.cmd first.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -I -c "import tkinter" 2>nul || (
  echo This Python has no tkinter. Install Python from python.org with "tcl/tk and IDLE" ticked, delete windows\.venv and run setup.cmd again.
  pause
  exit /b 1
)
start "" ".venv\Scripts\pythonw.exe" -I -B "..\desktop\open_gate_window.py"
