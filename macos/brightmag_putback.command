#!/bin/bash
# Sony A7C II (firmware 2.01): put back Focus Magnifier during Bright Monitoring unlock (brightmag_c2_v1).
VERSION="1.0"
printf '\033]0;%s\007' "A7C II put back Bright Monitoring Focus Magnifier - kit $VERSION"
echo "==== A7C II put back Bright Monitoring Focus Magnifier (brightmag_c2_v1), kit $VERSION ===="
cd "$(dirname "$0")" || exit 1
"$PWD/run.sh" apply --brightmag-putback "$@"
rc=$?
echo "(A7C II put back Bright Monitoring Focus Magnifier, kit $VERSION, finished)"
exit $rc
