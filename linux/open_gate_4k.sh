#!/bin/bash
# Sony A7C II (firmware 2.01): 4K open gate: 3840x2560 (XAVC HS 4K or XAVC S 4K, 24p; PAL: XAVC S 4K 25p), rear screen 3:2 with focus frames (the C2 preview cycle only with --cycle).
# FIELD TEST KIT (the 4K and 5.7K states have recorded on a contributor's A7C II). Writes TEMPORARY settings into the camera's memory. A cold boot (battery out for 10 seconds) returns it to stock.
# Asks whether the camera is set to NTSC (24p) or PAL (25p). Extra options are passed on, e.g.  --ntsc  --pal  --cycle  --dsq-menu  --replug  --dry-run  --selftest  --no-lcd32  --rate100  --no-meta
VERSION="1.0"
printf '\033]0;%s\007' "A7C II open gate 4k - kit $VERSION"
echo "==== A7C II open gate 4k, kit $VERSION: open_gate_apply_c2.py 4ec5215c2451 ===="
cd "$(dirname "$0")" || exit 1
"$PWD/run.sh" apply "$@"
rc=$?
echo "(A7C II open gate 4k, kit $VERSION, finished)"
exit $rc
