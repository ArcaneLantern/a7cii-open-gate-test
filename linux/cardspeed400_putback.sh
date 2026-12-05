#!/bin/bash
# Sony A7C II (firmware 2.01): put back tiered card-speed cap <= 400 Mbps (cardspeed400_c2_v1).
VERSION="1.0"
printf '\033]0;%s\007' "A7C II put back card-speed cap <=400M - kit $VERSION"
echo "==== A7C II put back card-speed cap <=400M (cardspeed400_c2_v1), kit $VERSION ===="
cd "$(dirname "$0")" || exit 1
"$PWD/run.sh" apply --cardspeed400-putback "$@"
rc=$?
echo "(A7C II put back card-speed cap <=400M, kit $VERSION, finished)"
exit $rc
