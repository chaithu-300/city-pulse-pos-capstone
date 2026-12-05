#!/usr/bin/env bash
set -e

echo "Initializing City Pulse POS workspace..."
mkdir -p data scripts

if [ ! -d ".venv" ]; then
    python3 -m venv .venv 2>/dev/null || python -m venv .venv
    echo "Virtual environment created at .venv"
fi

if [ -f ".venv/bin/activate" ]; then
    source .venv/bin/activate
elif [ -f ".venv/Scripts/activate" ]; then
    source .venv/Scripts/activate
else
    echo "Error: Could not find virtual environment activation script."
    exit 1
fi

pip install --upgrade pip
pip install -r requirements.txt

echo "Setup complete! Activate via: source .venv/bin/activate (or .venv\\Scripts\\activate on Windows)"