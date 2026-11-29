#!/bin/bash
# Sony A7C II (firmware 2.01): 4K open gate: 3840x2560 (XAVC HS 4K or XAVC S 4K, 24p; PAL: XAVC S 4K 25p), rear screen 3:2 with focus frames, C2 de-squeeze preview.
# UNTESTED ON AN A7C II. Writes TEMPORARY settings into the camera's memory. A cold boot (battery out for 10 seconds) returns it to stock.
# Asks whether the camera is set to NTSC (24p) or PAL (25p). Extra options are passed on, e.g.  --ntsc  --pal  --replug  --dry-run  --selftest  --no-cycle  --no-lcd32  --rate100  --no-meta
cd "$(dirname "$0")" || exit 1
exec "$PWD/run.sh" apply "$@"
