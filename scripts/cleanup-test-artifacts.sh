#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
WEBAPP_DIR="$ROOT_DIR/webapp"

if [[ ! -d "$WEBAPP_DIR" ]]; then
  echo "webapp directory not found at: $WEBAPP_DIR" >&2
  exit 1
fi

echo "Removing Playwright and test artifacts from $WEBAPP_DIR"
rm -rf "$WEBAPP_DIR/playwright-report" "$WEBAPP_DIR/test-results"
find "$WEBAPP_DIR" -type f -name ".last-run.json" -delete

echo "Cleanup complete"
