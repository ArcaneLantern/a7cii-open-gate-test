#!/bin/bash
# Sony A7C II (firmware 2.01): READ-ONLY: read this camera's software (build stamp and the files the kit patches), compare it with Sony's 2.01 and keep what differs, to send back (nothing is written; --small skips the three big files).
# READ-ONLY: nothing on the camera is written or changed; it reads files and compares them with Sony's 2.01.
# Asks whether the camera is set to NTSC (24p) or PAL (25p). Extra options are passed on, e.g.  --ntsc  --pal  --cycle  --dsq-menu  --replug  --dry-run  --selftest  --no-lcd32  --rate100  --no-meta
VERSION="1.0"
printf '\033]0;%s\007' "A7C II open gate collect camera info - kit $VERSION"
echo "==== A7C II open gate collect camera info, kit $VERSION: open_gate_apply_c2.py 4ec5215c2451 ===="
cd "$(dirname "$0")" || exit 1
"$PWD/run.sh" apply --collect "$@"
rc=$?
echo "(A7C II open gate collect camera info, kit $VERSION, finished)"
exit $rc
