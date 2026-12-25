@echo off
setlocal EnableExtensions DisableDelayedExpansion
for %%P in (py.exe) do set "launcher=%%~$PATH:P"
for %%P in (python.exe) do set "python=%%~$PATH:P"
if defined launcher (
    "%launcher%" -3 -I -B "%~dp0install.py"
) else if defined python (
    "%python%" -I -B "%~dp0install.py"
) else (
    echo Python 3.9 or newer is required. Install Python and try again.
    pause
    exit /b 1
)
set "result=%errorlevel%"
echo.
echo Will of Fire installer finished ^(exit code %result%^).
pause
exit /b %result%
