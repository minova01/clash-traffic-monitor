#!/bin/bash
set -eu
umask 077
cd "$(dirname "$0")/.."
dir="$HOME/Library/Application Support/Clash Traffic Monitor"
label=local.clash-traffic-monitor
plist="$HOME/Library/LaunchAgents/$label.plist"
test -e config.yaml || cp config.example.yaml config.yaml
python3 -c 'import monitor'
mkdir -p "$dir/web" "$HOME/Library/LaunchAgents"
cp monitor.py config.yaml "$dir/"
cp web/* "$dir/web/"
python3 - "$dir" "$label" "$plist" <<'PY'
import plistlib, sys
_, folder, label, path = sys.argv
with open(path, "wb") as f:
    plistlib.dump(dict(Label=label, ProgramArguments=[sys.executable, folder+"/monitor.py"],
                       RunAtLoad=True, KeepAlive={"SuccessfulExit":False},ThrottleInterval=30),f)
PY
uid=$(id -u)
if launchctl print "gui/$uid/$label" >/dev/null 2>&1; then
  launchctl bootout "gui/$uid/$label"
fi
launchctl bootstrap "gui/$uid" "$plist"
