#!/bin/bash
# Stops and removes the scheduled job. Leaves your PDFs, config and this folder in place.
LABEL="com.user.engineering-report"
launchctl bootout "gui/$(id -u)/$LABEL" 2>/dev/null || true
rm -f "$HOME/Library/LaunchAgents/$LABEL.plist"
echo "✓ scheduled job removed. Delete this folder to remove everything else."
