#!/bin/bash
# Sony A7C II (firmware 2.01): Unlock Focus Magnifier during Bright Monitoring (brightmag_c2_v1).
# OFFLINE-EMULATED ONLY — NOT YET RUN ON PHYSICAL A7C II HARDWARE.
VERSION="1.0"
printf '\033]0;%s\007' "A7C II Bright Monitoring Focus Magnifier - kit $VERSION"
echo "==== A7C II Focus Magnifier during Bright Monitoring (brightmag_c2_v1), kit $VERSION ===="
cd "$(dirname "$0")" || exit 1
"$PWD/run.sh" apply --brightmag-only "$@"
rc=$?
echo "(A7C II Bright Monitoring Focus Magnifier, kit $VERSION, finished)"
exit $rc
