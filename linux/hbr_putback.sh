#!/bin/bash
# Sony A7C II (firmware 2.01): put higher bitrates (hbr_c2_v1) back to stock.
VERSION="1.0"
printf '\033]0;%s\007' "A7C II put back higher bitrates - kit $VERSION"
echo "==== A7C II put back higher bitrates (hbr_c2_v1), kit $VERSION ===="
cd "$(dirname "$0")" || exit 1
"$PWD/run.sh" apply --hbr-putback "$@"
rc=$?
echo "(A7C II higher bitrates putback, kit $VERSION, finished)"
exit $rc
