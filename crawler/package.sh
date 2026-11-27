#!/usr/bin/env bash
set -euo pipefail

# Always build from this script's directory, regardless of the caller's cwd.
PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$PROJECT_DIR"

# Prefer the repository virtualenv; allow PYTHON_BIN to override it.
if [[ -n "${PYTHON_BIN:-}" ]]; then
  PYTHON="$PYTHON_BIN"
elif [[ -x "$PROJECT_DIR/../.venv/bin/python" ]]; then
  PYTHON="$PROJECT_DIR/../.venv/bin/python"
elif command -v python3 >/dev/null 2>&1; then
  PYTHON="$(command -v python3)"
else
  echo "ERROR: python3 not found. Set PYTHON_BIN=/path/to/python." >&2
  exit 1
fi

echo "Cleaning stale build metadata..."
rm -rf "$PROJECT_DIR/build" "$PROJECT_DIR/stocks_crawler.egg-info"

echo "Building stocks-crawler egg with: $PYTHON"
"$PYTHON" setup.py bdist_egg

echo
echo "Package created:"
find "$PROJECT_DIR/dist" -maxdepth 1 -type f -name 'stocks_crawler-*.egg' -print
