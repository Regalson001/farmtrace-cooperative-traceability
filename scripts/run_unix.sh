
#!/usr/bin/env bash

set -e

echo "====================================="
echo "       FARMTRACE APPLICATION"
echo "====================================="

if [ ! -d ".venv" ]; then
    python3 -m venv .venv
fi

source .venv/bin/activate

python -m pip install --upgrade pip

pip install -r requirements.txt

uvicorn app.main:app --reload
