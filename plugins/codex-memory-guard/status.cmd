@echo off
setlocal
echo Codex RAM Guard
echo.
python.exe -I -B "%~dp0scripts\codex_memory_guard.py" watch status
if errorlevel 1 goto failed
echo.
echo Windows launch settings
python.exe -I -B "%~dp0scripts\codex_memory_guard.py" watch autostart status
if errorlevel 1 goto failed
echo.
echo Auto Clean trims idle memory. Automatic process termination stays off.
pause
exit /b 0
:failed
echo Check that Python 3.11 or later is available on PATH.
pause
exit /b 1
