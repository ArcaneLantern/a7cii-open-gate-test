#!/bin/bash
# Sony A7C II (firmware 2.01): open-gate dead/hot-pixel fix (ddxbase_a7cii_v1, Issue #12).
# OFFLINE-EMULATED ONLY — NOT YET RUN ON PHYSICAL A7C II HARDWARE (same mechanism hardware-proven on ZV-E1 2.02).
# Writes TEMPORARY bytes into coprocessor RAM (2 atomic steps: cave at 0xc2ff40, then single commit word at 0x8dfc24).
# Put back with ddx_fix_putback.command or a 10-second cold boot (battery out).
VERSION="1.0"
printf '\033]0;%s\007' "A7C II open-gate dead/hot-pixel fix - kit $VERSION"
echo "==== A7C II open-gate dead/hot-pixel fix (ddxbase_a7cii_v1), kit $VERSION ===="
cd "$(dirname "$0")" || exit 1
"$PWD/run.sh" apply --ddx-fix-only "$@"
rc=$?
echo "(A7C II open-gate dead/hot-pixel fix, kit $VERSION, finished)"
exit $rc
