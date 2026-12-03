#!/bin/bash
# Sony A7C II (firmware 2.01): put back xml3x2_c2_v1 (restores hook 0x24f64c FIRST, then AVC level and cave in libmpr.so).
VERSION="1.0"
printf '\033]0;%s\007' "A7C II put back 3:2 XML sidecar + AVC level fix - kit $VERSION"
echo "==== A7C II put back xml3x2_c2_v1, kit $VERSION ===="
cd "$(dirname "$0")" || exit 1
"$PWD/run.sh" apply --xml3x2-putback "$@"
rc=$?
echo "(A7C II xml3x2_c2_v1 putback, kit $VERSION, finished)"
exit $rc
