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

PI_GIT=(git -c user.name="courts-monitor (Pi)" -c user.email="david.reevely@thelogic.co")

if ! git pull --rebase --autostash --quiet origin main; then
    if [ -d .git/rebase-merge ] || [ -d .git/rebase-apply ]; then
        # The rebase hit a conflict. Usually that's cache.json: a push from
        # here failed, then the backup GitHub workflow pushed its own cache.
        # Undo the rebase so the repo isn't left stuck mid-way, then merge
        # instead, resolving cache.json as the union of both sides.
        git rebase --abort
        if "${PI_GIT[@]}" merge --quiet --no-edit origin/main >/dev/null 2>&1; then
            echo "Merged GitHub's changes after a rebase conflict"
        elif [ "$(git diff --name-only --diff-filter=U)" = "cache.json" ] \
                && ./venv/bin/python3 merge_cache.py; then
            git add cache.json
            "${PI_GIT[@]}" commit --quiet --no-edit
            echo "cache.json changed both here and on GitHub; merged the two"
        else
            git merge --abort 2>/dev/null
            echo "WARNING: git pull failed (conflict outside cache.json); running with the local copy"
        fi
    else
        echo "WARNING: git pull failed; running with the local copy"
    fi
fi

echo "Run started $(date '+%Y-%m-%d %H:%M %Z')"
./venv/bin/python3 monitor.py
rc=$?

# Save the cache even if the monitor failed part-way: whatever it recorded
# was emailed, and must not be reported again tomorrow.
# "-- cache.json" commits that file alone, even if other edits are staged.
if ! git diff --quiet HEAD -- cache.json; then
    "${PI_GIT[@]}" commit --quiet -m "Update courts cache [skip ci]" -- cache.json
    if ! git push --quiet origin main; then
        echo "WARNING: cache push failed; it goes up with the next run"
    fi
fi

exit $rc
