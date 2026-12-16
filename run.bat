@echo off
setlocal EnableExtensions DisableDelayedExpansion
pushd "%~dp0"
if errorlevel 1 exit /b 1
if not exist ".venv\Scripts\python.exe" (
    echo HATA: .venv\Scripts\python.exe bulunamadi. README.md dosyasina bakin. 1>&2
    popd
    exit /b 2
)
set "mode="
if /i "%~1"=="--scheduled" set "mode=--scheduled"
".venv\Scripts\python.exe" -B -X utf8 "main.py" %mode%
set "DASHBOARD_EXIT_CODE=%ERRORLEVEL%"
popd
exit /b %DASHBOARD_EXIT_CODE%
