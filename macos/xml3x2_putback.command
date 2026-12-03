#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-only. Copyright (C) 2026 Maximapple (contributor; see NOTICE)
# Sony A7C II (firmware 2.01): put back xml3x2_c2_v1 (restores hook 0x24f64c FIRST, then AVC level and cave in libmpr.so).
VERSION="1.1"
printf '\033]0;%s\007' "A7C II put back 3:2 XML sidecar + AVC level fix - kit $VERSION"
echo "==== A7C II put back xml3x2_c2_v1, kit $VERSION ===="
echo "A7C II open gate test kit $VERSION (build bd37771995275bc46bb0bc73f8932905) - Copyright (C) 2026 Arcane Lantern, https://github.com/ArcaneLantern"
echo "GPL-3.0-only with additional terms (see NOTICE). No warranty: patching a camera is at your own risk."
cd "$(dirname "$0")" || exit 1
"$PWD/run.sh" apply --xml3x2-putback "$@"
rc=$?
echo "(A7C II xml3x2_c2_v1 putback, kit $VERSION, finished)"
exit $rc
