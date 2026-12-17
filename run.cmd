@echo off
setlocal
cd /d "%~dp0"
where python >nul 2>&1 || goto :missing
where npm >nul 2>&1 || goto :missing
if not exist ".venv\Scripts\python.exe" (
    python -m venv .venv || goto :failed
)
call ".venv\Scripts\activate.bat"
python -c "from importlib.metadata import version; assert all(version(n)==v for n,v in (l.strip().split('==') for l in open('requirements.txt') if l.strip()))" >nul 2>&1
if errorlevel 1 (
    python -m pip --isolated install --index-url https://pypi.org/simple --disable-pip-version-check --only-binary=:all: -r requirements.txt || goto :failed
)
if not exist "node_modules\.bin\vite.cmd" (
    call npm ci --ignore-scripts --include=dev --no-fund --no-audit --registry=https://registry.npmjs.org || goto :failed
)
call npm run build || goto :failed
if /i "%~1"=="review" (
    if /i "%~2"=="--check" (
        python -X utf8 -m scripts.reviewer --check || goto :failed
    ) else (
        python -X utf8 -m scripts.reviewer || goto :failed
    )
    exit /b 0
)
if /i "%~1"=="test" (
    python -X utf8 -m tests.audit || goto :failed
    call npm test || goto :failed
    exit /b 0
)
echo Open http://127.0.0.1:8765 in Chrome once the server is ready.
python -X utf8 -m engine.server || goto :failed
exit /b 0
:missing
echo Install Python 3.11+ and Node.js 22.12+ with npm on PATH.
:failed
echo Setup or execution failed. Read the first error above.
exit /b 1
