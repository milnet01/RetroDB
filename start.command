#!/bin/bash
# =============================================================================
# RETRODB - macOS Startup Script
# =============================================================================
# Double-click this file in Finder to start RetroDB
# Or run from Terminal: ./start.command
# =============================================================================

# Change to the script's directory
cd "$(dirname "$0")"

echo ""
echo "========================================================"
echo "  RetroDB - Retro Gaming ROM Library Manager"
echo "========================================================"
echo ""

# Check Python
if command -v python3 &> /dev/null; then
    PYTHON=python3
elif command -v python &> /dev/null; then
    PYTHON=python
else
    echo "ERROR: Python not found! Install from python.org or: brew install python3"
    echo "Press any key to exit..."
    read -n 1
    exit 1
fi

# RetroDB's own Python folder: install.py makes it where the system's Python
# forbids installing packages.
# One left half made, by an install that failed part way, is passed over.
pick_venv() {
    if .venv/bin/python -c "import flask" 2>/dev/null \
            || .venv/bin/python -m pip --version &> /dev/null; then
        PYTHON=.venv/bin/python
    fi
}
pick_venv
echo "  OK: Python found ($($PYTHON --version))"

# Resolve the port once (PORT -> RETRODB_PORT -> config default) so the banner
# matches what app.py actually binds.  A malformed
# value dies here with the message from server_port.py.
if ! SERVER_PORT=$($PYTHON server_port.py); then
    echo "Press any key to exit..."
    read -n 1
    exit 1
fi

# Check dependencies
if ! $PYTHON -c "import flask" 2>/dev/null; then
    echo "  Running the installer..."
    # install.py prefers `--require-hashes -r requirements.lock`; a bare
    # `pip install -r requirements.txt` here defeated that (Pass 59.12).
    if ! $PYTHON install.py; then
        echo "ERROR: dependency install failed — see the output above."
        echo "Press any key to exit..."
        read -n 1
        exit 1
    fi
    pick_venv
fi

# Create directories
$PYTHON installer_core.py

# Build CSS
$PYTHON build_css.py > /dev/null 2>&1

echo ""
echo "========================================================"
echo "  Starting RetroDB server..."
echo "  Local:   http://localhost:${SERVER_PORT}"
echo "  Press Ctrl+C to stop the server"
echo "========================================================"
echo ""

# app.py opens the browser once the port is bound (skipped under
# LocalWebServerManager, which has its own Open button).
RETRODB_OPEN_BROWSER=1 $PYTHON app.py
