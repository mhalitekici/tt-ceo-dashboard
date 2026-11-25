@echo off
setlocal EnableExtensions DisableDelayedExpansion
pushd "%~dp0.."
if errorlevel 1 exit /b 1
if not exist ".venv\Scripts\python.exe" (
    echo HATA: .venv\Scripts\python.exe bulunamadi. 1>&2
    popd
    exit /b 2
)
".venv\Scripts\python.exe" -B -X utf8 -m ticker.collect --config "config.txt" --publisher-config "ticker\publisher.json"
set "TICKER_EXIT_CODE=%ERRORLEVEL%"
popd
exit /b %TICKER_EXIT_CODE%
