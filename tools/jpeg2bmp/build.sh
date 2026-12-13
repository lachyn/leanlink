#!/bin/sh
# Rebuild ll_jpg2bmp (RISC-V 32, static musl) and the sha256 the firmware builder checks. Needs Zig 0.14.1
# (https://ziglang.org/download/); users who only build the firmware do NOT need Zig: the binary is committed.
# Usage: tools/jpeg2bmp/build.sh [native-output-path]   (native x86_64 build is for tests only)
set -eu
cd "$(dirname "$0")"
ZIG=${ZIG:-zig}
$ZIG cc -target riscv32-linux-musl -mcpu=generic_rv32+m+a+f+d+c -Os -static -s -fno-unwind-tables -fno-stack-protector \
	-ffunction-sections -fdata-sections -Wl,--gc-sections -o ll_jpg2bmp ll_jpg2bmp.c
sha256sum ll_jpg2bmp | awk '{print $1}' > ll_jpg2bmp.sha256
$ZIG cc -O2 -o "${1:-/tmp/ll_jpg2bmp_native}" ll_jpg2bmp.c
ls -l ll_jpg2bmp; cat ll_jpg2bmp.sha256
