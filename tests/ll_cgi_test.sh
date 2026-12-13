#!/bin/bash
# Test of the on-adapter ll.cgi (extracted from tools/build_patched_ota.py) under busybox sh.
# /mnt/UDISK and /mnt/logo are replaced by temp directories; "od" is made missing by an injected function so the
# hexdump path is the one exercised. Usage: tests/ll_cgi_test.sh   (needs busybox, python3)
set -u
HERE=$(cd "$(dirname "$0")/.." && pwd)
W=$(mktemp -d); trap 'rm -rf "$W"' EXIT
SH="busybox sh"
python3 - "$HERE" "$W" <<'PY'
import sys, struct, zlib, os, random
sys.path.insert(0, sys.argv[1] + "/tools")
import build_patched_ota as b
w = sys.argv[2]
open(w + "/ll.cgi.src", "wb").write(b.LL_CGI)
def png(wd, ht, ct=2, il=0, noise=0, pal=False, iend=True):
    def ch(t, d): return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d))
    bpp = {2: 3, 6: 4, 3: 1}[ct]
    r = random.Random(1)
    raw = b"".join(b"\0" + bytes((x * 7 + y) & 255 if not noise else r.randrange(256) for x in range(wd * bpp)) for y in range(ht))
    o = b"\x89PNG\r\n\x1a\n" + ch(b"IHDR", struct.pack(">IIBBBBB", wd, ht, 8, ct, 0, 0, il))
    if pal: o += ch(b"PLTE", bytes(i % 256 for i in range(768)))
    o += ch(b"IDAT", zlib.compress(raw))
    return o + (ch(b"IEND", b"") if iend else b"")
d = w + "/"
open(d + "ok1024", "wb").write(png(1024, 480))
open(d + "ok800", "wb").write(png(800, 480))
open(d + "ok768", "wb").write(png(768, 884))
open(d + "wrong", "wb").write(png(800, 480))
open(d + "rgba", "wb").write(png(1024, 480, 6))
open(d + "idx", "wb").write(png(1024, 480, 3, pal=True))
open(d + "inter", "wb").write(png(1024, 480, 2, il=1))
open(d + "noiend", "wb").write(png(1024, 480, iend=False))
open(d + "big", "wb").write(png(1024, 480) + b"\0" * 250000)
open(d + "mid", "wb").write((png(1024, 480) + b"\0" * 215000)[:215000])
open(d + "small", "wb").write(b"\x89PNG")
PY
U=$W/UDISK; L=$W/logo
FAILS=0
chk() { # name expected-regex actual
  if [[ "$3" =~ $2 ]]; then printf 'PASS %-44s %s\n' "$1" "$3"; else printf 'FAIL %-44s %s (want %s)\n' "$1" "$3" "$2"; FAILS=$((FAILS+1)); fi
}
reset_fs() { rm -rf "$U" "$L"; mkdir -p "$U" "$L"; printf 'CERT\n' > "$L/raa.crt"; }
# build CGI with injected shell functions ($1 = extra definitions)
mk() { { echo '#!/bin/sh'; echo 'od() { return 127; }'; echo "${1:-}"; sed -e "s#/mnt/UDISK#$U#g" -e "s#/mnt/logo#$L#g" "$W/ll.cgi.src" | tail -n +2; } > "$W/ll.cgi"; }
run() { # method query clen body
  env REQUEST_METHOD=$1 QUERY_STRING="$2" CONTENT_LENGTH="$3" $SH "$W/ll.cgi" < "${4:-/dev/null}" 2>&1 | tail -n1; }
sz() { stat -c %s "$W/$1"; }
reset_fs; mk
for c in "ok1024 1024x480" "ok800 800x480" "ok768 768x884"; do set -- $c
  chk "valid $2" '"ok":1' "$(run POST img=$2 $(sz $1) $W/$1)"; done
chk "stored in logo, not UDISK" '^1024x480.png 768x884.png 800x480.png$' "$(ls $L/ll_splash | tr '\n' ' ' | sed 's/ $//')"
chk "UDISK has no pictures" '^$' "$(ls -A $U)"
cmp -s $L/ll_splash/1024x480.png $W/ok1024 && chk "stored identical" . ok || chk "stored identical" . BAD
chk "status incl. free_kb" '"splash":\["1024x480","800x480","768x884"\],"free_kb":[0-9]+' "$(run GET '' '')"
chk "wrong size" 'not an 8-bit RGB PNG' "$(run POST img=1024x480 $(sz wrong) $W/wrong)"
chk "rgba" 'not an 8-bit RGB PNG' "$(run POST img=1024x480 $(sz rgba) $W/rgba)"
chk "indexed" 'not an 8-bit RGB PNG' "$(run POST img=1024x480 $(sz idx) $W/idx)"
chk "interlaced" 'not an 8-bit RGB PNG' "$(run POST img=1024x480 $(sz inter) $W/inter)"
chk "CL > body" 'incomplete|write failed' "$(run POST img=1024x480 $(( $(sz ok1024)+500 )) $W/ok1024)"
chk "missing IEND" 'truncated PNG' "$(run POST img=1024x480 $(sz noiend) $W/noiend)"
chk "oversize (>250000)" 'too large' "$(run POST img=1024x480 $(sz big) $W/big)"
chk "too small" 'too small' "$(run POST img=1024x480 50 $W/small)"
chk "CL=abc" 'bad length' "$(run POST img=1024x480 abc $W/ok1024)"
chk "GET upload" 'POST required' "$(run GET img=1024x480 100)"
chk "img=../x" '"free_kb"' "$(run POST img=../x $(sz ok1024) $W/ok1024)"
chk "img=1024x480/../a" '"free_kb"' "$(run POST 'img=1024x480/../a' $(sz ok1024) $W/ok1024)"
chk "clean=1" 'clean":1' "$(run GET clean=1 '')"; chk "flag in UDISK" '1' "$(ls $U | grep -c ll_clean_splash)"
chk "clean=0" 'clean":0' "$(run GET clean=0 '')"
chk "no leftovers/lock" '^$' "$(ls -A $U; ls -A $L/ll_splash | grep -v png)"
chk "raa.crt survives uploads" '^CERT$' "$(cat $L/raa.crt)"
chk "reset" '"splash":\[\]' "$(run GET img=reset '')"
chk "reset keeps raa.crt" '^CERT$' "$(cat $L/raa.crt)"; chk "reset removed ll_splash" '^0$' "$(ls $L | grep -c ll_splash)"
# locking
mkdir $U/ll_splash.lock; date +%s > $U/ll_splash.lock/t
chk "fresh lock -> busy" 'busy' "$(run POST img=1024x480 $(sz ok1024) $W/ok1024)"
echo 1000 > $U/ll_splash.lock/t
chk "stale stamp taken over" '"ok":1' "$(run POST img=1024x480 $(sz ok1024) $W/ok1024)"
mkdir $U/ll_splash.lock; touch -d '10 minutes ago' $U/ll_splash.lock
chk "stale lock w/o stamp (find)" '"ok":1' "$(run POST img=800x480 $(sz ok800) $W/ok800)"
mkdir -p $L/ll_splash; echo x > $L/ll_splash/.up.123
chk "leftover .up.* removed" '"ok":1' "$(run POST img=768x884 $(sz ok768) $W/ok768)"; chk "  gone" '^0$' "$(ls -A $L/ll_splash | grep -c '^\.up')"
# free space reserve: avail*1024 - CL must stay >= 100 KB
CL=$(sz ok1024); A=$(( (CL + 102399) / 1024 ))
mk "df() { echo hdr; echo \"x 9 9 $A 9% /\"; }"
chk "reserve violated by 1 byte -> no space" 'no space"' "$(run POST img=1024x480 $CL $W/ok1024)"
mk "df() { echo hdr; echo \"x 9 9 $((A+1)) 9% /\"; }"
chk "reserve satisfied -> ok" '"ok":1' "$(run POST img=1024x480 $CL $W/ok1024)"
mk "df() { echo hdr; echo \"x 9 9 304 9% /\"; }"
chk "304 KB free, 215 KB file -> no space" 'no space"' "$(run POST img=1024x480 $(sz mid) $W/mid)"
mk "df() { echo hdr; echo \"x 9 9 304 9% /\"; }"
chk "status free_kb from df" 'free_kb":304' "$(run GET '' '')"
mk 'df() { echo garbage; }'; chk "df garbage" 'no space info' "$(run POST img=1024x480 $CL $W/ok1024)"
mk 'df() { return 127; }';  chk "df missing" 'no space info' "$(run POST img=1024x480 $CL $W/ok1024)"
chk "status w/o df" 'free_kb":0' "$(run GET '' '')"
mk 'hexdump() { return 1; }'; chk "no hexdump and no od -> no hex tool" 'no hex tool' "$(run POST img=1024x480 $CL $W/ok1024)"
mk; chk "hexdump primary (od missing)" '"ok":1' "$(run POST img=1024x480 $CL $W/ok1024)"
chk "raa.crt still there" '^CERT$' "$(cat $L/raa.crt)"
echo; [ $FAILS = 0 ] && echo "ALL PASSED" || { echo "$FAILS FAILED"; exit 1; }
