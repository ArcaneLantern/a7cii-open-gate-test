#!/bin/bash
# Sony A7C II (firmware 2.01): put back third-party battery % display & caution suppression (battpct_c2_v1).
VERSION="1.0"
printf '\033]0;%s\007' "A7C II put back third-party battery % - kit $VERSION"
echo "==== A7C II put back third-party battery % & caution (battpct_c2_v1), kit $VERSION ===="
cd "$(dirname "$0")" || exit 1
"$PWD/run.sh" apply --battpct-putback "$@"
rc=$?
echo "(A7C II put back third-party battery %, kit $VERSION, finished)"
exit $rc
