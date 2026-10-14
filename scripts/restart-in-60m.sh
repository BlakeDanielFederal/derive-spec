#!/bin/bash
# Restart the derive-spec session in 60 minutes: opens a new Claude Code session in the repo,
# pointed at resume.md.
DIR="$(cd "$(dirname "$0")/.." && pwd)"
(
  sleep 3600
  osascript -e "tell application \"Terminal\" to activate" \
            -e "tell application \"Terminal\" to do script \"cd $DIR && claude \\\"Continue: read resume.md and pick up Phase 4\\\"\"" >/dev/null 2>&1 \
    || osascript -e "display notification \"derive-spec: time to resume (see resume.md)\" with title \"Claude restart\""
) & disown
echo "Scheduled a resume in 60 minutes (opens Terminal in $DIR). Leave this machine logged in."
