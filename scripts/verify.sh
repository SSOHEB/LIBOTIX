#!/bin/sh
set -u
cd "$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)" || exit 1

if [ -n "${VIRTUAL_ENV:-}" ] && [ -x "$VIRTUAL_ENV/bin/python" ]; then
    PYTHON_BIN="$VIRTUAL_ENV/bin/python"
elif [ -n "${VIRTUAL_ENV:-}" ] && [ -x "$VIRTUAL_ENV/Scripts/python.exe" ]; then
    PYTHON_BIN="$VIRTUAL_ENV/Scripts/python.exe"
elif [ -x .venv/bin/python ]; then
    PYTHON_BIN=".venv/bin/python"
elif [ -x .venv/Scripts/python.exe ]; then
    PYTHON_BIN=".venv/Scripts/python.exe"
elif command -v python >/dev/null 2>&1; then
    PYTHON_BIN="python"
elif command -v python3 >/dev/null 2>&1; then
    PYTHON_BIN="python3"
else
    echo 'FAIL: contract validation (no python or python3 interpreter found)'
    echo 'NOT RUN: mock tests'
    exit 1
fi

if [ ! -f reference/api/tests/validate_contracts.py ]; then
    echo 'FAIL: contract validation (missing reference/api/tests/validate_contracts.py)'
    echo 'NOT RUN: mock tests'
    exit 1
fi
if "$PYTHON_BIN" reference/api/tests/validate_contracts.py; then
    echo 'PASS: contract validation'
else
    echo 'FAIL: contract validation'
    echo 'NOT RUN: mock tests'
    exit 1
fi
if [ ! -f reference/api/tests/test_mock.py ]; then
    echo 'FAIL: mock tests (missing reference/api/tests/test_mock.py)'
    exit 1
fi
if "$PYTHON_BIN" -m pytest -q reference/api/tests/test_mock.py; then
    echo 'PASS: mock tests'
else
    echo 'FAIL: mock tests'
    exit 1
fi
