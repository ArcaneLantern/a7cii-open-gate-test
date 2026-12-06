#!/bin/bash
# Sony A7C II (firmware 2.01): put the card-speed step (cardspeed_c2_v1) back to stock (level 20).
# Writes TEMPORARY bytes into libmpr.so in RAM. A cold boot (battery out for 10 seconds) also restores stock.
VERSION="1.0"
printf '\033]0;%s\007' "A7C II put back card-speed check - kit $VERSION"
echo "==== A7C II put back card-speed check (cardspeed_c2_v1), kit $VERSION ===="
cd "$(dirname "$0")" || exit 1
exec "$PWD/run.sh" apply --cardspeed-putback "$@"
