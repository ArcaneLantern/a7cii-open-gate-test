#!/bin/bash
# Sony A7C II (firmware 2.01): put the 5.7K state back to stock step by step (a cold boot does the same; if C2 steps the preview, press it in movie mode until the screen is at 3:2 first).
# FIELD TEST KIT (the 4K and 5.7K states have recorded on a contributor's A7C II). Writes TEMPORARY settings into the camera's memory. A cold boot (battery out for 10 seconds) returns it to stock.
# Asks whether the camera is set to NTSC (24p) or PAL (25p). Extra options are passed on, e.g.  --ntsc  --pal  --cycle  --dsq-menu  --replug  --dry-run  --selftest  --no-lcd32  --rate100  --no-meta
VERSION="0.9"
printf '\033]0;%s\007' "A7C II open gate putback 5.7k - kit $VERSION"
echo "==== A7C II open gate putback 5.7k, kit $VERSION: open_gate_apply_c2.py e3c2d27ac816 ===="
cd "$(dirname "$0")" || exit 1
"$PWD/run.sh" apply --real57 --putback "$@"
rc=$?
echo "(A7C II open gate putback 5.7k, kit $VERSION, finished)"
exit $rc
