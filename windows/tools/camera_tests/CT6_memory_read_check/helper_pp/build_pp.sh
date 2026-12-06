#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-only. Copyright (C) 2026 Arcane Lantern <https://github.com/ArcaneLantern>
# Build CT6 levels 36 (check), 37 (apply) and 38 (put back) for a menu design of the A7C II menu branch from the UNCHANGED helper/readcheck.c
# with -DPB_H (2026-11-29; FX2 1.01: dsqmenu_fx2_v1, modding/FX2_PORT_DSQMENU.md). Run gen_pb_pp.py first.
# usage: build_pp.sh [design] [prefix] [suffix]     default dsqmenu_fx2_v1 -> ../helper_fx2/libJit_fx2_U36.so, U37.so, U38.so (step letter U)
#   A7C II (2026-11-29): build_pp.sh dsqmenu_c2_v1 "$PWD/../helper_c2/libJit_c2_level" _dsqmenu_c2_v1
#                        -> ../helper_c2/libJit_c2_level36_dsqmenu_c2_v1.so, level37_..., level38_... (that kit's naming)
# Flags are those of helper/rebuild.sh and helper_fx2/build_fx2_write.sh; levels 36 to 38 call nothing outside themselves (no libsencore).
set -e
H="$(cd "$(dirname "$0")" && pwd)"
D="${1:-dsqmenu_fx2_v1}"
OUT="${2:-$H/../helper_fx2/libJit_fx2_U}"
SUF="${3:-}"
cd "$H/../helper"
CC=(../../../work/venv_zig/Scripts/python.exe -m ziglang cc -target aarch64-linux-gnu -std=gnu11 -O1 -Wall -Wextra -Werror -fPIC -shared -nostdlib -ffreestanding
    -fno-stack-protector -fno-builtin -fno-asynchronous-unwind-tables -Wl,-soname,libJit.so -Wl,--no-undefined -Wl,-z,now -g0 -s -Wl,-z,max-page-size=4096)
for L in 36 37 38; do
  "${CC[@]}" -DLEVEL=$L "-DPB_H=\"../helper_pp/expected_pb_$D.h\"" readcheck.c -o "$OUT$L$SUF.so"
  echo "$(sha256sum "$OUT$L$SUF.so" | cut -d' ' -f1) $(stat -c %s "$OUT$L$SUF.so") level $L $D"
done
