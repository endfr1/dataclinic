@echo off
cd /d "%~dp0"
powershell -NoProfile -Command "try { if ((Invoke-WebRequest -UseBasicParsing http://127.0.0.1:8533/_stcore/health -TimeoutSec 2).Content -eq 'ok') { exit 0 } } catch {} exit 1" && (start "" http://127.0.0.1:8533 & exit /b 0)
if not exist .venv\Scripts\streamlit.exe (
    set "UV_CACHE_DIR=%CD%\.cache"
    uv venv --no-managed-python --python 3.14 || goto fail
    uv pip install --system-certs -r requirements.txt || goto fail
)
.venv\Scripts\python.exe -m streamlit run app.py --server.port 8533 --browser.serverAddress 127.0.0.1
exit /b
:fail
echo Install Python 3.14 and uv, then try again.
pause

