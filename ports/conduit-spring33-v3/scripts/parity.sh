#!/usr/bin/env bash
# Run the ds2 parity harness for one change and record the verdicts.
#   scripts/parity.sh openspec/changes/<change-id> [--scenario RULE-NNN]
# Without --scenario, runs every key of the change that has an action in an
# drafted act (parity/acts.json) or an act.py override, one key at a time (a key with no action - not observable
# over HTTP - would otherwise stop the whole run with a setup error), and lists
# the keys left without an action.
# Needs both systems running: legacy Rails on :3000, this port on :8080.
set -uo pipefail
cd "$(dirname "$0")/.."
export DS2_PARITY_LEGACY_URL="${DS2_PARITY_LEGACY_URL:-http://localhost:3000}"
export DS2_PARITY_MODERN_URL="${DS2_PARITY_MODERN_URL:-http://localhost:8083}"
export DS2_PARITY_LEGACY_DB="${DS2_PARITY_LEGACY_DB:-/home/user/run/rails-legacy/db/development.sqlite3}"
export DS2_PARITY_MODERN_DB="${DS2_PARITY_MODERN_DB:-postgresql://conduit:conduit@localhost:5432/conduit_v3}"
change="${1%/}"; shift
mkdir -p build/parity
if [ "${1:-}" = "--scenario" ]; then
  keys="$2"
else
  keys=$(python3 - "$change" <<'EOF'
import json, sys
sys.path.insert(0, ".derive-spec/parity/adapters")
import act
act_keys = set()
import glob as _g
for _f in _g.glob(sys.argv[1] + "/parity/acts.json"):
    act_keys |= {k for k, a in json.load(open(_f)).get("acts", {}).items() if a.get("steps")}
act_keys |= set(getattr(act, "OVERRIDES", set()))
scen = json.load(open(sys.argv[1] + "/parity/scenarios.json"))["scenarios"]
have = [s["key"] for s in scen if s["key"] in act_keys]
none = [s["key"] for s in scen if s["key"] not in act_keys]
if none:
    print("no action (not HTTP-observable): " + " ".join(none), file=sys.stderr)
print(" ".join(have))
EOF
)
fi
worst=0
for key in $keys; do
  out="build/parity/$(basename "$change")-$key.json"
  python3 .derive-spec/parity/harness.py "$change" --scenario "$key" > "$out"
  rc=$?
  if [ $rc -eq 2 ]; then echo "$key: harness setup error (exit 2), see stderr above" >&2; worst=2; continue; fi
  ds2 parity record --stdin . < "$out" > /dev/null || echo "$key: parity record rejected the output" >&2
  [ $rc -gt $worst ] && worst=$rc
done
echo "harness worst exit $worst for $(basename "$change")"
exit $worst
