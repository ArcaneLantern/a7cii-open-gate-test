#!/bin/bash
# Sony A7C II (firmware 2.01): 4-Axis Anamorphic IBIS Roll Lock (ibisroll_c2_v1).
# OFFLINE-EMULATED ONLY — NOT YET RUN ON PHYSICAL A7C II HARDWARE (same mechanism hardware-proven on ZV-E1 / FX3).
# Writes TEMPORARY bytes into coprocessor RAM (1 step: 5 words in cpapp-b.bin).
# Put back with ibisroll_putback.command or a 10-second cold boot (battery out).
VERSION="1.0"
printf '\033]0;%s\007' "A7C II IBIS Roll Lock - kit $VERSION"
echo "==== A7C II 4-Axis Anamorphic IBIS Roll Lock (ibisroll_c2_v1), kit $VERSION ===="
cd "$(dirname "$0")" || exit 1
"$PWD/run.sh" apply --ibisroll-only "$@"
rc=$?
echo "(A7C II IBIS Roll Lock, kit $VERSION, finished)"
exit $rc
