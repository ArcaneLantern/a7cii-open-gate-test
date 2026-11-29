#!/bin/bash
# Sony A7C II (firmware 2.01): put back open_gate_4k_dsq_menu without a cold boot: choose 3:2 in the De-Squeeze menu first (and press C2 to 3:2 if the cycle is on). The menu first, then the screen, encoder side, output size, sensor step, raw write buffer.
# UNTESTED ON AN A7C II. Writes TEMPORARY settings into the camera's memory. A cold boot (battery out for 10 seconds) returns it to stock.
# Asks whether the camera is set to NTSC (24p) or PAL (25p). Extra options are passed on, e.g.  --ntsc  --pal  --cycle  --dsq-menu  --replug  --dry-run  --selftest  --no-lcd32  --rate100  --no-meta
VERSION="0.8"
printf '\033]0;%s\007' "A7C II open gate putback 4k dsq menu - kit $VERSION"
echo "==== A7C II open gate putback 4k dsq menu, kit $VERSION: open_gate_apply_c2.py 3befd822d60f ===="
cd "$(dirname "$0")" || exit 1
"$PWD/run.sh" apply --putback --dsq-menu "$@"
rc=$?
echo "(A7C II open gate putback 4k dsq menu, kit $VERSION, finished)"
exit $rc
