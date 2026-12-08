#!/bin/sh
# Double-click to set up and start Care Overview (needs Python 3).
cd "$(dirname "$0")" || exit 1
[ -d .venv ] || python3 -m venv .venv || exit 1
. .venv/bin/activate
pip install -q -r requirements.txt || exit 1
python db.py --init || exit 1
echo "Care Overview is at http://127.0.0.1:5001 (press Ctrl+C to stop)"
(sleep 2; open http://127.0.0.1:5001 2>/dev/null || xdg-open http://127.0.0.1:5001) &
flask --app app.py run --port 5001
