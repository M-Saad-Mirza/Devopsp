@echo off
setlocal
cd /d "%~dp0fine_tuning\trained" || goto failed
if exist ".venv\Scripts\python.exe" (
  ".venv\Scripts\python.exe" -m pip --version >nul 2>&1
  if not errorlevel 1 goto install
)
if exist ".venv" (
  ren ".venv" ".venv.incomplete.%RANDOM%.%RANDOM%" || goto failed
)
py -3.12 -m venv .venv
if not errorlevel 1 goto install
py -3.11 -m venv .venv
if not errorlevel 1 goto install
python -c "import sys; assert (3,11) <= sys.version_info[:2] <= (3,13)" || goto needpython
python -m venv .venv || goto failed
:install
set "PY=.venv\Scripts\python.exe"
"%PY%" -m pip install torch==2.8.0 --index-url https://download.pytorch.org/whl/cpu || goto failed
"%PY%" -m pip install -r requirements.txt || goto failed
"%PY%" ask.py
if errorlevel 1 goto failed
exit /b 0
:needpython
echo Install 64-bit Python 3.12 with the Python launcher and Add Python to PATH selected.
:failed
echo Setup or launch failed. Check the message above.
pause
exit /b 1
