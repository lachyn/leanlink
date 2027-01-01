#!/bin/bash
# Test of the boot fragment of lyLink.sh that keeps a copy of /mnt/UDISK/videoInfo in /mnt/logo. Usage: tests/ll_videoinfo_test.sh
set -u
. "$(dirname "$0")/need.sh"
need busybox python3
HERE=$(cd "$(dirname "$0")/.." && pwd)
W=$(mktemp -d); trap 'rm -rf "$W"' EXIT
python3 - "$HERE" "$W" <<'PY'
import sys
sys.path.insert(0, sys.argv[1] + "/tools")
import build_patched_ota as b
open(sys.argv[2] + "/lyLink.sh", "wb").write(b.render_ly_link_sh(b.PROFILES["6071"]))
def vi(name, w, h, n=364, tail=b"a"):
    open(sys.argv[2] + "/" + name, "wb").write((b"\x03\x07\x24\x20" + w.to_bytes(4, "little") + h.to_bytes(4, "little") + b"\x02\0\0\0").ljust(n, tail))
vi("good", 1280, 720); vi("other", 800, 480); vi("zero", 0, 0); vi("short", 1280, 720, 100)
PY
sed -n '/ll_vi() {/,/^\tfi$/p' "$W/lyLink.sh" > "$W/frag"
[ -s "$W/frag" ] || { echo "fragment not found"; exit 1; }
FAILS=0
U=$W/mnt/UDISK/videoInfo; K=$W/mnt/logo/ll_videoinfo
# t NAME <file in UDISK or -> <copy or -> <expected UDISK or -> <expected copy or ->
t() {
  rm -rf "$W/mnt"; mkdir -p "$W/mnt/UDISK" "$W/mnt/logo"
  [ "$2" = - ] || cp "$W/$2" "$U"; [ "$3" = - ] || cp "$W/$3" "$K"
  sed "s#/mnt/#$W/mnt/#g" "$W/frag" > "$W/run.sh"; out=$(busybox sh "$W/run.sh" 2>&1)
  ok=1; [ -z "$out" ] || ok=0
  if [ "$4" = - ]; then [ -e "$U" ] && ok=0; else cmp -s "$W/$4" "$U" || ok=0; fi
  if [ "$5" = - ]; then [ -e "$K" ] && ok=0; else cmp -s "$W/$5" "$K" || ok=0; fi
  if [ $ok = 1 ]; then echo "PASS $1"; else echo "FAIL $1 $out"; FAILS=$((FAILS+1)); fi
}
t "first good file is copied"            good  -     good good
t "missing after an update: put back"    -     good  good good
t "zeros are replaced by the copy"       zero  good  good good
t "truncated file is replaced"           short good  good good
t "new car: the copy follows"            other good  other other
t "nothing stored: nothing happens"      -     -     -    -
t "zeros are never copied"               zero  -     zero -
t "unusable copy is not put back"        -     short -    short
exit $FAILS
