#!/usr/bin/env bash
# Cold-start reproducibility check. Requires Python 3.9+ only (no third-party packages).
set -euo pipefail
cd "$(dirname "$0")/.."
exec python3 scripts/verify.py "$@"
