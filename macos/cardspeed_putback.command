#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-only. Copyright (C) 2026 Maximapple (contributor; see NOTICE)
# Sony A7C II (firmware 2.01): put the card-speed step (cardspeed_c2_v1) back to stock (level 20).
# Writes TEMPORARY bytes into libmpr.so in RAM. A cold boot (battery out for 10 seconds) also restores stock.
VERSION="1.1"
printf '\033]0;%s\007' "A7C II put back card-speed check - kit $VERSION"
echo "==== A7C II put back card-speed check (cardspeed_c2_v1), kit $VERSION ===="
echo "A7C II open gate test kit $VERSION (build bd37771995275bc46bb0bc73f8932905) - Copyright (C) 2026 Arcane Lantern, https://github.com/ArcaneLantern"
echo "GPL-3.0-only with additional terms (see NOTICE). No warranty: patching a camera is at your own risk."
cd "$(dirname "$0")" || exit 1
exec "$PWD/run.sh" apply --cardspeed-putback "$@"
