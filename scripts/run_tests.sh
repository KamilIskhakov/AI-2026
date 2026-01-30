#!/usr/bin/env bash
# Run full test batch before data processing (per project rule).
set -e
cd "$(dirname "$0")/.."
python -m pytest tests/ -v
