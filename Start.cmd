@echo off
setlocal
cd /d "%~dp0"
set "PYTHONUTF8=1"
set "PY=%USERPROFILE%\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe"
if not exist ".deps\cv2\__init__.py" if not exist ".runtime\cv2\__init__.py" goto setup
if exist "%PY%" goto run
:setup
set "PY=%CD%\.venv\Scripts\python.exe"
if exist "%PY%" goto libraries
where py >nul 2>nul
if errorlevel 1 (python -m venv .venv) else (py -3 -m venv .venv)
if not exist "%PY%" goto fail
:libraries
if not exist ".venv\ready" (
  "%PY%" -m pip install -r requirements.txt
  if errorlevel 1 goto fail
  echo ok>.venv\ready
)
if not exist ".models\u2netp.onnx" "%PY%" vision.py
:run
"%PY%" app.py %1
if not errorlevel 1 exit /b 0
:fail
echo Please check Python 3.11 or 3.12, internet access and README.md.
pause
exit /b 1
