#!/bin/bash
# Sony A7C II (firmware 2.01): put back 4-Axis Anamorphic IBIS Roll Lock (ibisroll_c2_v1).
# Restores the 5 coprocessor Roll IBIS words back to stock (level 17).
VERSION="1.0"
printf '\033]0;%s\007' "A7C II put back IBIS Roll Lock - kit $VERSION"
echo "==== A7C II put back IBIS Roll Lock (ibisroll_c2_v1), kit $VERSION ===="
cd "$(dirname "$0")" || exit 1
"$PWD/run.sh" apply --ibisroll-only --putback "$@"
rc=$?
echo "(A7C II put back IBIS Roll Lock, kit $VERSION, finished)"
exit $rc
