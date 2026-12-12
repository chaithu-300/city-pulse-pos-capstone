#!/usr/bin/env bash
set -e

echo "Initializing City Pulse POS workspace..."
mkdir -p data scripts reports

# On Windows "python3" can be a Microsoft Store shortcut that does not run,
# so use the first command that really works.
PYTHON=""
for candidate in python3 python; do
    if "$candidate" -c "import venv" >/dev/null 2>&1; then
        PYTHON="$candidate"
        break
    fi
done
if [ -z "$PYTHON" ]; then
    echo "Python 3 was not found. Install it and run this script again."
    exit 1
fi

if [ ! -d ".venv" ]; then
    "$PYTHON" -m venv .venv
    echo "Virtual environment created at .venv"
fi

# Windows keeps the activate script in Scripts/, macOS and Linux in bin/.
if [ -f ".venv/Scripts/activate" ]; then
    ACTIVATE=".venv/Scripts/activate"
else
    ACTIVATE=".venv/bin/activate"
fi

source "$ACTIVATE"
python -m pip install --upgrade pip
python -m pip install -r requirement.txt

echo "Setup complete! Activate via: source $ACTIVATE"
