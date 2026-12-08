@echo off
rem Double-click to set up and start Care Overview (needs Python 3).
cd /d "%~dp0"
if not exist .venv py -3 -m venv .venv || goto fail
call .venv\Scripts\activate.bat
pip install -q -r requirements.txt || goto fail
python db.py --init || goto fail
echo Care Overview is at http://127.0.0.1:5001 (press Ctrl+C to stop)
start "" cmd /c "timeout /t 2 >nul & start http://127.0.0.1:5001"
flask --app app.py run --port 5001
goto :eof
:fail
echo Setup failed. See the message above.
pause
