#!/usr/bin/env bash
# Run the ds2 parity harness for one change and record the verdicts.
#   scripts/parity.sh openspec/changes/<change-id> [--scenario RULE-NNN]
# Needs both systems running: legacy Rails on :3000, this port on :8080.
set -uo pipefail
cd "$(dirname "$0")/.."
export DS2_PARITY_LEGACY_URL="${DS2_PARITY_LEGACY_URL:-http://localhost:3000}"
export DS2_PARITY_MODERN_URL="${DS2_PARITY_MODERN_URL:-http://localhost:8080}"
export DS2_PARITY_LEGACY_DB="${DS2_PARITY_LEGACY_DB:-/home/user/run/rails-legacy/db/development.sqlite3}"
export DS2_PARITY_MODERN_DB="${DS2_PARITY_MODERN_DB:-postgresql://conduit:conduit@localhost:5432/conduit}"
mkdir -p build/parity
out="build/parity/$(basename "$1").json"
python3 .derive-spec/parity/harness.py "$@" > "$out"
rc=$?
if [ $rc -eq 2 ]; then echo "harness setup error (exit 2): see stderr above" >&2; exit 2; fi
ds2 parity record --stdin . < "$out"
echo "harness exit $rc; verdicts in $out"
exit $rc
