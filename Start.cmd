@echo off
setlocal
cd /d "%~dp0" || goto failed

where py >nul 2>&1
if errorlevel 1 (
    python -m rag_eval_bench.dashboard --open-browser
) else (
    py -3 -m rag_eval_bench.dashboard --open-browser
)
if errorlevel 1 goto failed

exit /b 0

:failed
echo RAG Eval Bench could not run. Check the message above and make sure Python 3.10 or later is installed.
pause
exit /b 1
