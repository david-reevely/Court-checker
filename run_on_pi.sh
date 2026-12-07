#!/bin/bash
# Runs the courts monitor on the Pi (cron, weekday mornings; see README).
#
#   1. Pull the latest code and cache.json from GitHub.
#   2. Run the monitor (env.sh, sourced by the crontab line, supplies the
#      Gmail app password and the watchlist export URL and token).
#   3. Commit cache.json and push it back, so GitHub keeps the cache's history
#      and the Actions workflow can still take over if the Pi is down.
#
# Failures print a WARNING line; cron-health's daily check looks for them.

cd "$(dirname "$0")" || exit 1

if ! git pull --rebase --autostash --quiet origin main; then
    echo "WARNING: git pull failed; running with the local copy"
fi

echo "Run started $(date '+%Y-%m-%d %H:%M %Z')"
./venv/bin/python3 monitor.py
rc=$?

# Save the cache even if the monitor failed part-way: whatever it recorded
# was emailed, and must not be reported again tomorrow.
# "-- cache.json" commits that file alone, even if other edits are staged.
if ! git diff --quiet HEAD -- cache.json; then
    git -c user.name="courts-monitor (Pi)" -c user.email="david.reevely@thelogic.co" \
        commit --quiet -m "Update courts cache [skip ci]" -- cache.json
    if ! git push --quiet origin main; then
        echo "WARNING: cache push failed; it goes up with the next run"
    fi
fi

exit $rc
