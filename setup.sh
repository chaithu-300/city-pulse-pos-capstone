#!/usr/bin/env bash
set -e

echo "Initializing City Pulse POS workspace..."
mkdir -p data scripts

if [ ! -d ".venv" ]; then
    python3 -m venv .venv
    echo "Virtual environment created at .venv"
fi

if [ -f ".venv/Scripts/activate" ]; then
    source .venv/Scripts/activate
else
    source .venv/bin/activate
fi
python -m pip install --upgrade pip
python -m pip install -r requirement.txt

echo "Setup complete! Activate via: source .venv/bin/activate"
