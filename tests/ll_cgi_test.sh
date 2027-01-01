#!/bin/bash
# Test of the on-adapter ll.cgi (extracted from tools/build_patched_ota.py) under busybox sh.
# /mnt/UDISK, /mnt/logo and the helper path are replaced by temp directories; "od" is made missing by an injected function so the
# hexdump path is the one exercised. Usage: tests/run.sh (everything in Docker) or tests/ll_cgi_test.sh   (needs busybox, hexdump, python3, ImageMagick, the native ll_jpg2bmp from tools/jpeg2bmp/build.sh)
set -u
# stop early with a clear message instead of dozens of misleading failures
. "$(dirname "$0")/need.sh"
need busybox python3 convert hexdump
HERE=$(cd "$(dirname "$0")/.." && pwd)
W=$(mktemp -d); trap 'rm -rf "$W"' EXIT
SH="busybox sh"
python3 - "$HERE" "$W" <<'PY'
import sys
sys.path.insert(0, sys.argv[1] + "/tools")
import build_patched_ota as b
w = sys.argv[2]
open(w + "/ll.cgi.src", "wb").write(b.LL_CGI)
PY
# test pictures made with ImageMagick; the native build of ll_jpg2bmp stands in for the adapter's RISC-V binary
J=${LL_JPG2BMP_NATIVE:-/tmp/ll_jpg2bmp_native}
[ -x "$J" ] || { echo "build the native helper first: tools/jpeg2bmp/build.sh"; exit 2; }
mkj() { convert -size "$2" plasma:fractal -quality 85 "$W/$1.jpg"; }
mkj ok1024 1024x480; mkj ok800 800x480; mkj ok768 768x884; mkj wrong 800x480
convert -size 1024x480 xc:red -quality 85 "$W/red.jpg"
head -c 20000 "$W/ok1024.jpg" > "$W/trunc"
convert -size 1024x480 xc:white -depth 8 "$W/notjpg.png"
head -c 300001 /dev/urandom | { printf '\xff\xd8\xff'; cat; } > "$W/big"
head -c 249000 /dev/urandom | { printf '\xff\xd8\xff'; cat; } > "$W/mid"
printf '\xff\xd8\xff' > "$W/small"
cp "$W/ok1024.jpg" "$W/ok1024"; cp "$W/ok800.jpg" "$W/ok800"; cp "$W/ok768.jpg" "$W/ok768"; cp "$W/wrong.jpg" "$W/wrong"
U=$W/UDISK; L=$W/logo
FAILS=0
chk() { # name expected-regex actual
  if [[ "$3" =~ $2 ]]; then printf 'PASS %-44s %s\n' "$1" "$3"; else printf 'FAIL %-44s %s (want %s)\n' "$1" "$3" "$2"; FAILS=$((FAILS+1)); fi
}
reset_fs() { rm -f "$W/restart_flag"; rm -rf "$U" "$L"; mkdir -p "$U" "$L"; printf 'CERT\n' > "$L/raa.crt"; }
# build CGI with injected shell functions ($1 = extra definitions)
mk() { { echo '#!/bin/sh'; echo 'od() { return 127; }'; echo "${1:-}"; sed -e "s#/tmp/ll_restart_needed#$W/restart_flag#g" -e "s#/tmp/ll_up#$W/ram_up#g" -e "s#/mnt/UDISK#$U#g" -e "s#/mnt/customer/app/ll_jpg2bmp#$J#g" -e "s#/mnt/logo#$L#g" "$W/ll.cgi.src" | tail -n +2; } > "$W/ll.cgi"; }
run() { # method query clen body
  env REQUEST_METHOD=$1 QUERY_STRING="$2" CONTENT_LENGTH="$3" $SH "$W/ll.cgi" < "${4:-/dev/null}" 2>&1 | tail -n1; }
sz() { stat -c %s "$W/$1"; }
reset_fs; mk
chk "fresh: no restart flag" '"restart":0' "$(run GET '' '')"
chk "GET status leaves flag unset" '^0$' "$(ls $W | grep -c restart_flag)"
chk "failed upload leaves flag unset" 'too small' "$(run POST img=1024x480 50 $W/small)"; chk "  flag still unset" '^0$' "$(ls $W | grep -c restart_flag)"
for c in "ok1024 1024x480" "ok800 800x480" "ok768 768x884"; do set -- $c
  chk "valid $2" '"ok":1' "$(run POST img=$2 $(sz $1) $W/$1)"; done
chk "upload sets restart flag" '^1$' "$(ls $W | grep -c restart_flag)"
chk "status shows restart" '"restart":1' "$(run GET '' '')"
chk "stored in logo, not UDISK" '^1024x480.jpg 768x884.jpg 800x480.jpg$' "$(ls $L/ll_splash | tr '\n' ' ' | sed 's/ $//')"
chk "UDISK has no pictures" '^$' "$(ls -A $U)"
cmp -s $L/ll_splash/1024x480.jpg $W/ok1024 && chk "stored identical" . ok || chk "stored identical" . BAD
chk "status incl. free_kb" '"splash":\["1024x480","800x480","768x884"\],"free_kb":[0-9]+' "$(run GET '' '')"
SKB=$(( ( $(sz ok1024) + $(sz ok800) + $(sz ok768) + 1023 ) / 1024 ))
chk "status splash_kb = total of the jpgs (rounded up)" "\"splash_kb\":$SKB," "$(run GET '' '')"
chk "wrong size (800x480 as 1024x480)" 'not a JPEG of this size' "$(run POST img=1024x480 $(sz wrong) $W/wrong)"
chk "wrong size (1024x480 as 768x884)" 'not a JPEG of this size' "$(run POST img=768x884 $(sz ok1024) $W/ok1024)"
chk "PNG rejected" 'not a JPEG"' "$(run POST img=1024x480 $(sz notjpg.png) $W/notjpg.png)"
chk "plain colour JPEG ok" '"ok":1' "$(run POST img=1024x480 $(sz red.jpg) $W/red.jpg)"
chk "helper missing" 'no decoder' "$(sed -i "s#^J=.*#J=/nonexistent#" $W/ll.cgi; run POST img=1024x480 $(sz ok1024) $W/ok1024)"; mk
chk "CL > body" 'incomplete|write failed' "$(run POST img=1024x480 $(( $(sz ok1024)+500 )) $W/ok1024)"
chk "truncated JPEG" 'not a JPEG of this size' "$(run POST img=1024x480 $(sz trunc) $W/trunc)"
chk "oversize (>300000)" 'too large' "$(run POST img=1024x480 $(sz big) $W/big)"
chk "too small" 'too small' "$(run POST img=1024x480 50 $W/small)"
chk "CL=abc" 'bad length' "$(run POST img=1024x480 abc $W/ok1024)"
chk "GET upload" 'POST required' "$(run GET img=1024x480 100)"
chk "img=../x" '"free_kb"' "$(run POST img=../x $(sz ok1024) $W/ok1024)"
chk "img=1024x480/../a" '"free_kb"' "$(run POST 'img=1024x480/../a' $(sz ok1024) $W/ok1024)"
chk "clean=1" 'clean":1' "$(run GET clean=1 '')"; chk "flag in logo" '1' "$(ls $L | grep -c ll_clean_splash)"
chk "clean=0" 'clean":0' "$(run GET clean=0 '')"
chk "cplog off by default" '"cplog":0' "$(run GET '' '')"
chk "cplog=1" 'cplog":1' "$(run GET cplog=1 '')"; chk "  flag file for the start script" '^1$' "$(ls $L | grep -c '^ll_cp_debug$')"
chk "cplog stays on in the status" 'cplog":1' "$(run GET '' '')"
chk "cplog=0" 'cplog":0' "$(run GET cplog=0 '')"; chk "  flag file gone" '^0$' "$(ls $L | grep -c ll_cp_debug)"
chk "btwait off by default" '"btwait":0' "$(run GET '' '')"
chk "btwait=1" 'btwait":1' "$(run GET btwait=1 '')"; chk "  flag file for the start script" '^1$' "$(ls $L | grep -c '^ll_bt_wait$')"
chk "btwait=0" 'btwait":0' "$(run GET btwait=0 '')"; chk "  flag file gone" '^0$' "$(ls $L | grep -c ll_bt_wait)"
echo VI > $L/ll_videoinfo; run GET img=reset '' >/dev/null
chk "picture reset keeps the picture format copy" '^VI$' "$(cat $L/ll_videoinfo)"
chk "vinfo=reset" '"btwait":0' "$(run GET vinfo=reset '')"; chk "  copy gone" '^0$' "$(ls $L | grep -c ll_videoinfo)"
chk "no leftovers/lock" '^$' "$(ls -A $U; ls -A $L/ll_splash | grep -v jpg)"
chk "raa.crt survives uploads" '^CERT$' "$(cat $L/raa.crt)"
chk "reset" '"splash":\[\]' "$(run GET img=reset '')"
mkdir -p $L/ll_splash; echo old > $L/ll_splash/800x480.png; echo new > $L/ll_splash/800x480.jpg
chk "reset also removes legacy PNG" '"splash":\[\]' "$(run GET img=reset '')"; chk "  legacy gone" '^0$' "$(ls $L | grep -c ll_splash)"
chk "reset keeps raa.crt" '^CERT$' "$(cat $L/raa.crt)"; chk "reset removed ll_splash" '^0$' "$(ls $L | grep -c ll_splash)"
# locking
mkdir $U/ll_splash.lock; date +%s > $U/ll_splash.lock/t
chk "fresh lock -> busy" 'busy' "$(run POST img=1024x480 $(sz ok1024) $W/ok1024)"
echo 1000 > $U/ll_splash.lock/t
chk "stale stamp taken over" '"ok":1' "$(run POST img=1024x480 $(sz ok1024) $W/ok1024)"
# python3 sets the time: busybox touch does not understand "10 minutes ago"
mkdir $U/ll_splash.lock; python3 -c 'import os, sys, time; t = time.time() - 600; os.utime(sys.argv[1], (t, t))' $U/ll_splash.lock
mkdir -p $L/ll_splash; echo old > $L/ll_splash/800x480.png
chk "stale lock w/o stamp (find)" '"ok":1' "$(run POST img=800x480 $(sz ok800) $W/ok800)"
rm -rf $U/ll_splash.lock   # a failure above must not block all following uploads
chk "upload replaces legacy PNG of same size" '^0$' "$(ls $L/ll_splash | grep -c 800x480.png)"
mkdir -p $L/ll_splash; echo x > $L/ll_splash/.up.123
chk "leftover .up.* removed" '"ok":1' "$(run POST img=768x884 $(sz ok768) $W/ok768)"; chk "  gone" '^0$' "$(ls -A $L/ll_splash | grep -c '^\.up')"
# free space reserve: avail*1024 - CL must stay >= 64 KB
CL=$(sz ok1024); A=$(( (CL + 65535) / 1024 ))
rm -f "$L/ll_splash/1024x480.jpg"
mk "df() { echo hdr; echo \"x 9 9 $A 9% /\"; }"
chk "reserve violated by 1 byte -> no space" 'no space"' "$(run POST img=1024x480 $CL $W/ok1024)"
mk "df() { echo hdr; echo \"x 9 9 $((A+1)) 9% /\"; }"
chk "reserve satisfied -> ok" '"ok":1' "$(run POST img=1024x480 $CL $W/ok1024)"
# replacing an existing file: its size counts as available (old 1024x480.jpg = OLDB bytes, new upload NEWB bytes)
OLDB=$(sz ok1024); NEWB=$(sz red.jpg); rm -rf "$L/ll_splash"; mkdir -p "$L/ll_splash"; cp "$W/ok1024" "$L/ll_splash/1024x480.jpg"
A=$(( (NEWB + 65535) / 1024 ))   # A*1024 - NEWB < 64 KB, but with the old file it is enough
[ $(( A * 1024 + OLDB - NEWB )) -ge 65536 ] || echo "test setup: old file too small"
mk "df() { echo hdr; echo \"x 9 9 $A 9% /\"; }"
chk "no existing file of that size -> no space" 'no space"' "$(run POST img=768x884 $NEWB $W/red.jpg)"
chk "replace: below need+reserve alone, ok with old file" '"ok":1' "$(run POST img=1024x480 $NEWB $W/red.jpg)"
mk "df() { echo hdr; echo \"x 9 9 304 9% /\"; }"
chk "304 KB free, 249 KB file -> no space" 'no space"' "$(run POST img=1024x480 $(sz mid) $W/mid)"
mk "df() { echo hdr; echo \"x 9 9 304 9% /\"; }"
chk "status free_kb from df" 'free_kb":304' "$(run GET '' '')"
# the new picture does not fit next to the old one (cp fails while the old one is there): the old one makes room
full='cp() { [ -f "'$L'/ll_splash/1024x480.jpg" ] && { : > "$2"; return 1; }; command cp "$@"; }'
rm -rf "$L/ll_splash"; mkdir -p "$L/ll_splash"; cp "$W/ok1024" "$L/ll_splash/1024x480.jpg"; mk "$full"
chk "no room next to the old one -> replaced" '"ok":1' "$(run POST img=1024x480 $NEWB $W/red.jpg)"
cmp -s "$L/ll_splash/1024x480.jpg" "$W/red.jpg" && chk "  new picture stored" . ok || chk "  new picture stored" '^ok$' BAD
cp "$W/ok1024" "$L/ll_splash/1024x480.jpg"
chk "broken picture with no room" 'not a JPEG of this size' "$(run POST img=1024x480 $(sz trunc) $W/trunc)"
cmp -s "$L/ll_splash/1024x480.jpg" "$W/ok1024" && chk "  old picture kept" . ok || chk "  old picture kept" '^ok$' BAD
mk 'cp() { : > "$2"; return 1; }'
chk "flash cannot be written -> error" 'write failed' "$(run POST img=1024x480 $NEWB $W/red.jpg)"
mk 'cp() { command head -c 10 "$1" > "$2"; }'
chk "short copy without an error -> error" 'write failed' "$(run POST img=1024x480 $NEWB $W/red.jpg)"
chk "  no staging files left" '^$' "$(ls -A $L/ll_splash | grep up; ls $W | grep ram_up)"
mk 'df() { echo garbage; }'; chk "df garbage" 'no space info' "$(run POST img=1024x480 $CL $W/ok1024)"
mk 'df() { return 127; }';  chk "df missing" 'no space info' "$(run POST img=1024x480 $CL $W/ok1024)"
chk "status w/o df" 'free_kb":0' "$(run GET '' '')"
mk 'hexdump() { return 1; }'; chk "no hexdump and no od -> no hex tool" 'no hex tool' "$(run POST img=1024x480 $CL $W/ok1024)"
mk; chk "hexdump primary (od missing)" '"ok":1' "$(run POST img=1024x480 $CL $W/ok1024)"
chk "raa.crt still there" '^CERT$' "$(cat $L/raa.crt)"
rm -f "$W/restart_flag"; run GET clean=1 '' >/dev/null; chk "clean=1 sets flag" '^1$' "$(ls $W | grep -c restart_flag)"
rm -f "$W/restart_flag"; run GET clean=0 '' >/dev/null; chk "clean=0 sets flag" '^1$' "$(ls $W | grep -c restart_flag)"
rm -f "$W/restart_flag"; chk "reset reports restart" '"restart":1' "$(run GET img=reset '')"; chk "  flag set" '^1$' "$(ls $W | grep -c restart_flag)"
echo; [ $FAILS = 0 ] && echo "ALL PASSED" || { echo "$FAILS FAILED"; exit 1; }
