
@echo off

echo =====================================
echo       FARMTRACE APPLICATION
echo =====================================

if not exist .venv (
    echo Creating Python environment...
    py -m venv .venv
)

call .venv\Scripts\activate

echo Installing dependencies...

python -m pip install --upgrade pip
pip install -r requirements.txt

echo Starting FarmTrace...

uvicorn app.main:app --reload

pause
