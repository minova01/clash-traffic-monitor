#!/bin/bash
set -eu
label=local.clash-traffic-monitor
target="gui/$(id -u)/$label"
if launchctl print "$target" >/dev/null 2>&1; then
  launchctl bootout "$target"
fi
plist="$HOME/Library/LaunchAgents/$label.plist"
if test -f "$plist"; then unlink "$plist"; fi
echo "已取消自启，保留运行文件、配置和历史数据。"
