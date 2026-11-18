@echo off
setlocal EnableExtensions DisableDelayedExpansion
pushd "%~dp0"
if errorlevel 1 exit /b 1
if not exist ".venv\Scripts\python.exe" (
    echo HATA: .venv\Scripts\python.exe bulunamadi. Kurulum kilavuzunu izleyin. 1>&2
    popd
    exit /b 2
)
".venv\Scripts\python.exe" "main.py" --mode test
set "DASHBOARD_EXIT_CODE=%ERRORLEVEL%"
popd
exit /b %DASHBOARD_EXIT_CODE%
