@echo off
setlocal
cd /d "%~dp0"
set "TRACEWEAVER_PYTHON="
for /d %%D in ("%APPDATA%\uv\python\cpython-3.12.*-windows-x86_64-none") do if exist "%%~fD\python.exe" set "TRACEWEAVER_PYTHON=%%~fD\python.exe"
if defined TRACEWEAVER_PYTHON (
  "%TRACEWEAVER_PYTHON%" -m traceweaver demo
) else (
  py -3.12 -m traceweaver demo
)
echo.
pause
