#!/bin/bash
# <xbar.title>CCF Deadlines</xbar.title>
# <swiftbar.schedule>* * * * *</swiftbar.schedule>
# <swiftbar.hideAbout>true</swiftbar.hideAbout>
# <swiftbar.hideRunInTerminal>true</swiftbar.hideRunInTerminal>
# <swiftbar.hideLastUpdated>true</swiftbar.hideLastUpdated>
# <swiftbar.hideDisablePlugin>true</swiftbar.hideDisablePlugin>
# <swiftbar.hideSwiftBar>true</swiftbar.hideSwiftBar>

set -euo pipefail

plugin_dir="$(CDPATH= cd -- "$(/usr/bin/dirname "$0")" && pwd -P)"
export CCFDDL_PLUGIN_PATH="$plugin_dir/${0##*/}"
runtime="$plugin_dir/.ccfddl"
exec "$runtime/.venv/bin/python3" "$runtime/ccfddl.py" "$@"
