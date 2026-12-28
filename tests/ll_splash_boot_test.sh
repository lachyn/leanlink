#!/bin/bash
# Test of the boot fragments of the generated lyLink.sh that decode /mnt/logo/ll_splash/<WxH>.jpg (Android Auto and
# CarPlay branch) under busybox sh. /mnt, /tmp and WORKDIR are temp directories; the native ll_jpg2bmp build
# (tools/jpeg2bmp/build.sh) stands in for the RISC-V binary. Usage: tests/ll_splash_boot_test.sh
set -u
# stop early with a clear message instead of dozens of misleading failures
. "$(dirname "$0")/need.sh"
need busybox python3 convert file
HERE=$(cd "$(dirname "$0")/.." && pwd)
J=${LL_JPG2BMP_NATIVE:-/tmp/ll_jpg2bmp_native}
[ -x "$J" ] || { echo "build the native helper first: tools/jpeg2bmp/build.sh"; exit 2; }
W=$(mktemp -d); trap 'rm -rf "$W"' EXIT
python3 - "$HERE" "$W" <<'PY'
import sys
sys.path.insert(0, sys.argv[1] + "/tools")
import build_patched_ota as b
open(sys.argv[2] + "/lyLink.sh", "wb").write(b.render_ly_link_sh(b.PROFILES["5140"]))
PY
SH="busybox sh"
$SH -n "$W/lyLink.sh" || exit 1
# AA fragment: from the clean/custom start screen comment to the raa.crt link; CP fragment: custom picture loop
sed -n '/# Clean start screen (flag)/,/ln -sf \$WORKDIR\/raa.crt/p' "$W/lyLink.sh" | sed '$d' > "$W/aa.frag"
sed -n '/# Custom start screen picture (one file/,/logwrapper \$WORKDIR\/ly_testcp/p' "$W/lyLink.sh" | sed '$d' > "$W/cp.frag"
FAILS=0
chk() { if [[ "$3" =~ $2 ]]; then printf 'PASS %-52s %s\n' "$1" "$3"; else printf 'FAIL %-52s %s (want %s)\n' "$1" "$3" "$2"; FAILS=$((FAILS+1)); fi; }
mkj() { convert -size "$2" plasma:fractal -quality 85 "$1"; }
setup() { # fresh fake device
  R=$W/dev; rm -rf "$R"; mkdir -p "$R/mnt/logo/ll_splash" "$R/mnt/UDISK" "$R/tmp/app/logo" "$R/work/logo" "$R/work/ll_blank"
  cp "$J" "$R/work/ll_jpg2bmp"; for f in 1024x480 800x480 768x884; do echo STOCK > "$R/work/logo/$f.png"; cp "$R/work/logo/$f.png" "$R/tmp/app/logo/$f.png"; done
  echo BG > "$R/work/logo/bg.png"; touch "$R/work/ll_blank/my.ttf" "$R/work/ll_blank/bticon.png" "$R/work/ll_blank/back_48.png"; echo CERT > "$R/mnt/logo/raa.crt"
}
run() { # branch
  sed -e 's#/mnt/#@M@#g' -e 's#/tmp/#@T@#g' -e "s#@M@#$R/mnt/#g" -e "s#@T@#$R/tmp/#g" "$W/$1.frag" > "$R/$1.sh"
  ( WORKDIR=$R/work; export WORKDIR; $SH "$R/$1.sh" ) 2>&1
}
setup
mkj $R/mnt/logo/ll_splash/1024x480.jpg 1024x480; mkj $R/mnt/logo/ll_splash/800x480.jpg 800x480; mkj $R/mnt/logo/ll_splash/768x884.jpg 768x884
out=$(run aa)
chk "AA: log line, no clock arithmetic" 'start screen 1024x480 done' "$out"
chk "no date +%s in lyLink.sh boot decode" '^0$' "$(grep -c 'date +%s' "$W/lyLink.sh")"
for s in 1024x480 800x480 768x884; do
  chk "AA: bmp $s is a 24-bit BMP" "${s%x*} x ${s#*x} x 24" "$(file -b $R/tmp/ll_splash/$s.bmp)"
  chk "AA: raaui/$s.png -> bmp" "ll_splash/$s.bmp" "$(readlink $R/tmp/raaui/$s.png)"
  chk "AA: raaui/cp_$s.png -> bmp" "ll_splash/$s.bmp" "$(readlink $R/tmp/raaui/cp_$s.png)"
done
chk "AA: other logo files linked" 'work/logo/bg.png' "$(readlink $R/tmp/raaui/bg.png)"
chk "AA: raa.crt untouched" '^CERT$' "$(cat $R/mnt/logo/raa.crt)"
chk "AA: no .tmp left" '^0$' "$(ls $R/tmp/ll_splash | grep -c tmp)"
setup; mkj $R/mnt/logo/ll_splash/800x480.jpg 800x480
head -c 5000 $R/mnt/logo/ll_splash/800x480.jpg > $R/mnt/logo/ll_splash/1024x480.jpg   # corrupt
out=$(run cp)
chk "CP: good size is a symlink to the bmp" 'll_splash/800x480.bmp$' "$(readlink $R/tmp/app/logo/800x480.png)"
chk "CP: cp_800x480 is a symlink to the bmp" 'll_splash/800x480.bmp$' "$(readlink $R/tmp/app/logo/cp_800x480.png)"
chk "CP: symlink resolves to a 24-bit BMP" '800 x 480 x 24' "$(file -L -b $R/tmp/app/logo/800x480.png)"
chk "CP: stock file of vendor logo dir untouched" '^STOCK$' "$(cat $R/work/logo/800x480.png)"
chk "CP: corrupt JPEG -> stock stays" '^STOCK$' "$(cat $R/tmp/app/logo/1024x480.png)"
chk "CP: corrupt JPEG -> no bmp, no tmp" '^0$' "$(ls $R/tmp/ll_splash | grep -c 1024)"
chk "CP: missing size -> stock stays" '^STOCK$' "$(cat $R/tmp/app/logo/768x884.png)"
setup; echo corrupt > $R/mnt/logo/ll_splash/1024x480.jpg
out=$(run aa)
chk "AA: only corrupt JPEG -> raaui is the vendor logo dir" 'work/logo$' "$(readlink $R/tmp/raaui)"
setup; echo LEGACY > $R/mnt/logo/ll_splash/800x480.png
run aa >/dev/null
chk "AA: legacy PNG still linked" 'mnt/logo/ll_splash/800x480.png' "$(readlink $R/tmp/raaui/800x480.png)"
setup; echo LEGACY > $R/mnt/logo/ll_splash/800x480.png; run cp >/dev/null
chk "CP: legacy PNG linked, not copied" 'mnt/logo/ll_splash/800x480.png$' "$(readlink $R/tmp/app/logo/800x480.png)"
chk "CP: legacy PNG content" '^LEGACY$' "$(cat $R/tmp/app/logo/800x480.png)"
setup; out=$(run aa)
chk "AA: no pictures -> nothing decoded" '^$' "$out"
# CarPlay screen size (issue #3): the picture is prepared for the car's screen, a circle must come out round there
sed -n '/# Custom start screen picture (one file/,/logwrapper \$WORKDIR\/ly_testcp/p' "$W/lyLink.sh" | sed '$d' > "$W/size.frag"
circle() { convert -size "$2" xc:'#203040' -fill none -stroke white -strokewidth 4 -draw "circle $3 $4" -quality 95 "$1"; }
shape() { convert "$1" -resize "$2!" -fuzz 40% -fill black +opaque white -trim -format '%w %h %X %Y' info: | awk -v s="$2" '{ split(s, a, "x"); d = $1 - $2; cx = $3 + $1 / 2 - a[1] / 2; cy = $4 + $2 / 2 - a[2] / 2
  print (d * d <= 9 && cx * cx <= 9 && cy * cy <= 9) ? "round+centred" : "bad " $0 }'; }
for c in "1024x480 512,240 512,100 1920 720" "800x480 400,240 400,100 768 720"; do set -- $c
  setup; circle $R/mnt/logo/ll_splash/$1.jpg $1 $2 $3; echo "$4 $5" > $R/mnt/logo/ll_cp_size; run size >/dev/null
  chk "CP: $1 on a $4x$5 screen" '^round.centred$' "$(shape $R/tmp/ll_splash/$1.bmp $4x$5)"
done
for bad in '' '1920' '1920 720 9' 'a b' '1920;reboot 720'; do
  setup; circle $R/mnt/logo/ll_splash/1024x480.jpg 1024x480 512,240 512,100; echo "$bad" > $R/mnt/logo/ll_cp_size; run size >/dev/null
  chk "CP: bad size '$bad' -> picture as it is" '^round.centred$' "$(shape $R/tmp/ll_splash/1024x480.bmp 1024x480)"
done
setup; circle $R/mnt/logo/ll_splash/1024x480.jpg 1024x480 512,240 512,100; echo "1 1" > $R/mnt/logo/ll_cp_size; run size >/dev/null
chk "CP: absurd size -> vendor picture" '^STOCK$' "$(cat $R/tmp/app/logo/1024x480.png)"
setup; circle $R/mnt/logo/ll_splash/1024x480.jpg 1024x480 512,240 512,100; echo "1920 720" > $R/mnt/logo/ll_cp_size; run aa >/dev/null
chk "AA: the CarPlay size is not used" '^round.centred$' "$(shape $R/tmp/ll_splash/1024x480.bmp 1024x480)"
# remembering the size: the real awk and shell loop with a fake logcat
sed -n "/# Remember the car's CarPlay screen size/,/^\t) &\$/p" "$W/lyLink.sh" | sed 's/^\(\t)\) &$/\1/' > "$W/save.frag"
chk "size loop found in lyLink.sh" 'logcat -d' "$(cat "$W/save.frag")"
line='01-01 00:00:09.268   190   381 I lyx264  : genH264.cpp:115 ly_startEncode2() ly_startEncode2 huw =1920  huh =720  bgw =1024  bgh =480  ver =x'
save() { mkdir -p $R/bin; printf '#!/bin/sh\ncat "%s/log"\n' "$R" > $R/bin/logcat; printf '#!/bin/sh\n' > $R/bin/sync; chmod +x $R/bin/*; echo "$1" > $R/log
  sed -e 's#/mnt/#@M@#g' -e 's#/tmp/#@T@#g' -e "s#@M@#$R/mnt/#g" -e "s#@T@#$R/tmp/#g" -e 's/^\(\t*\)sleep 15$/\1:/' "$W/save.frag" > $R/save.sh; PATH=$R/bin:$PATH $SH $R/save.sh; }
setup; save "$line"; chk "size from the log is saved" '^1920 720$' "$(cat $R/mnt/logo/ll_cp_size)"; chk "  no staging file left" '^0$' "$(ls $R/mnt/logo | grep -c new)"
save "${line/1920/768}"; chk "another car replaces it" '^768 720$' "$(cat $R/mnt/logo/ll_cp_size)"
setup; touch $R/tmp/ll_size_reset; save "$line"; chk "size stays forgotten after Restore default" '^0$' "$(ls $R/mnt/logo | grep -c cp_size)"
setup; save 'I lyx264  : ly_startEncode2() start'; chk "no size in the log -> nothing saved" '^0$' "$(ls $R/mnt/logo | grep -c cp_size)"
setup; save "${line/1920/99999}"; chk "absurd size in the log -> nothing saved" '^0$' "$(ls $R/mnt/logo | grep -c cp_size)"
# invisible font: SDL_ttf must draw it (vendor program: "Text has zero width") and nothing may be visible
chk "CP: clean start screen hides both arrow files" '^2$' "$(grep -c 'll_blank/back_48.png /tmp/app/logo/\(48X48.png\)\{0,1\}$' "$W/lyLink.sh")"
chk "CarPlay font: drawable and invisible" '^ok$' "$(python3 - "$HERE" "$W" 2>&1 <<'PY' | tail -1
import sys, glob
sys.path.insert(0, sys.argv[1] + "/tools")
import build_patched_ota as b, pygame.font as f, pygame
src = open(sorted(glob.glob("/usr/share/fonts/**/DejaVuSans.ttf", recursive=True))[0], "rb").read()
open(sys.argv[2] + "/f.ttf", "wb").write(b.blank_ttf(src, keep_widths=True))
f.init()
for size in (12, 20, 30, 48):
    for text in ("LeanLink-F02F", "1"):
        s = f.Font(sys.argv[2] + "/f.ttf", size).render(text, True, (255, 255, 255))
        assert s.get_width() > 0 and pygame.mask.from_surface(s, 0).count() == 0
print("ok")
PY
)"
echo; [ $FAILS = 0 ] && echo "ALL PASSED" || { echo "$FAILS FAILED"; exit 1; }
