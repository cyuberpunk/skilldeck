#!/bin/sh
# Run every engine suite. moon calls this; make test calls the files directly.
set -e
cd "$(dirname "$0")"
for f in test_*.py; do
  python3 "$f"
done
