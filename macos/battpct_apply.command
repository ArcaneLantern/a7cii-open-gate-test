#!/bin/bash
# Sony A7C II (firmware 2.01): Third-party battery % display & caution suppression (battpct_c2_v1).
# OFFLINE-EMULATED ONLY — NOT YET RUN ON PHYSICAL A7C II HARDWARE.
VERSION="1.0"
printf '\033]0;%s\007' "A7C II third-party battery % - kit $VERSION"
echo "==== A7C II third-party battery % & caution off (battpct_c2_v1), kit $VERSION ===="
cd "$(dirname "$0")" || exit 1
"$PWD/run.sh" apply --battpct-only "$@"
rc=$?
echo "(A7C II third-party battery %, kit $VERSION, finished)"
exit $rc
