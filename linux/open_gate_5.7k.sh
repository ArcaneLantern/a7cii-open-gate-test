#!/bin/bash
# Sony A7C II (firmware 2.01): 5.7K open gate: 5760x3840 at 300 Mbps on the 100M settings (use a fast card; --rate100 for the menu's rate), rear screen 3:2 (the C2 preview cycle only with --cycle).
# UNTESTED ON AN A7C II. Writes TEMPORARY settings into the camera's memory. A cold boot (battery out for 10 seconds) returns it to stock.
# Asks whether the camera is set to NTSC (24p) or PAL (25p). Extra options are passed on, e.g.  --ntsc  --pal  --cycle  --dsq-menu  --replug  --dry-run  --selftest  --no-lcd32  --rate100  --no-meta
VERSION="0.8"
printf '\033]0;%s\007' "A7C II open gate 5.7k - kit $VERSION"
echo "==== A7C II open gate 5.7k, kit $VERSION: open_gate_apply_c2.py 3befd822d60f ===="
cd "$(dirname "$0")" || exit 1
"$PWD/run.sh" apply --real57 "$@"
rc=$?
echo "(A7C II open gate 5.7k, kit $VERSION, finished)"
exit $rc
