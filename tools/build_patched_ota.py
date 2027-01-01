#!/usr/bin/env python3
"""Build the LeanLink firmware (patched vendor OTA) for ly6071 and ly5140 adapters.

Input is the vendor's own stock OTA (update.img) for the model; it is not part of this repository
(see docs/BUILDING.md). The builder

1. decrypts the OTA, verifies the MD5 envelope, the CPIO checksums and sw-description;
2. unpacks the `customer` SquashFS and replaces:
   - app/lyLink.sh, app/lyLoadModule.sh, app/blink.sh: start scripts with the fixes
     (USB re-bind watchdog, /tmp/udhcpd.conf, no HiCar P2P / fake BLE identity, Android Auto default
     after a reset, channel 36 default, CarPlay -> Android Auto switch, LeanLink-xxxx name);
   - app/otto_goc: stub (Ottopilot BLE daemon disabled);
   - app/system.json: LeanLink version string (ends with ".LL", ".LL-debug" for --debug) and LED pin;
   - ota/www/index.html + js/cpbox.js: web UI patched in place (LeanLink look, verified local upload,
     link to the newest release, settings with explanations, private problem report);
   - app/logo/*.png: LeanLink splash screens from tools/branding/png/;
   - adds app/ll_blank/ (an empty-glyph copy of the vendor font my.ttf and transparent copies of bticon.png and
     back_48.png) and ota/www/cgi-bin/ll.cgi: the "Clean start screen" option (flag /mnt/logo/ll_clean_splash,
     issue #1): the start scripts swap them in so the car screen shows no Bluetooth name, version or icons;
     ll.cgi also stores a custom start screen picture (/mnt/logo/ll_splash/<WxH>.jpg, JPEGs made by the browser and
     checked on the adapter with app/ll_jpg2bmp --check); at boot the start scripts decode it into a BMP in RAM with
     app/ll_jpg2bmp (the vendor converter has no JPEG decoder) and use that instead of app/logo/<WxH>.png and
     cp_<WxH>.png; ll_jpg2bmp is the prebuilt RISC-V binary tools/jpeg2bmp/ll_jpg2bmp (source and build.sh there,
     sha256 checked here);
3. rebuilds the SquashFS with the original block size, timestamp and size limit (inode count = original
   plus the files LeanLink adds);
4. re-packs the CPIO archive, wraps and encrypts it, then decrypts the written file again and compares.

--debug (research only) additionally starts a root shell over HTTP on port 8080 without any password. Anyone on
the box Wi-Fi gets root, so never give such an image to others (see docs/BUILDING.md, "Research and debugging").

Everything the firmware changes is in this file (scripts inline), in tools/webui/ and in
tools/branding/png/. The vendor's binaries, kernel and bootloader are untouched.

This file is generated from the LeanLink development repository; keep changes in sync there.
"""

from __future__ import annotations

import argparse
import dataclasses
import hashlib
import json
import os
import shutil
import struct
import subprocess
import sys
import tempfile
import zlib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import leanlink_ota as lo

BASE = Path(__file__).resolve().parent.parent
SPLASH_DIR = Path(__file__).resolve().parent / "branding" / "png"
JPG2BMP_DIR = Path(__file__).resolve().parent / "jpeg2bmp"
UNUSED_PICTURES = ("bt04_battery_5.png", "bt04_battery_10.png", "bt04_battery_20.png", "ottopilot.png", "ottopilot_aa.png")
CUSTOMER_SIZE_LIMIT = 0x3A0000  # size of the customer partition (3,801,088 bytes)


@dataclasses.dataclass(frozen=True)
class ModelProfile:
    model_id: str
    ly_project: str
    radio_desc: str
    crypto_flag: str
    testcp_flag: str
    led_cfg: str
    patched_appver: str
    stock_relpath: str
    out_relpath: str
    cert_relpath: str = ""  # optional vendor OTA whose app/raa.crt (Android Auto certificate) replaces the stock one


PROFILES: dict[str, ModelProfile] = {
    "6071": ModelProfile(
        model_id="6071",
        ly_project="ly6071",
        radio_desc="Allwinner V821B + AIC8800D80",
        crypto_flag="-k4",
        testcp_flag="-c=1",
        led_cfg="7-5",
        patched_appver="26122232.6071.2.LL",
        stock_relpath="stock/update_26101215.6071.2.img",
        out_relpath="build/update_aa_fixed.img",
        # No newer stable firmware for ly6071 yet; take only the renewed Android Auto certificate (valid until
        # 2027-02-03 instead of 2026-12-23) from the vendor's test build. raaservice is identical in both.
        cert_relpath="stock/test_26123014.6071.2.img",
    ),
    "5140": ModelProfile(
        model_id="5140",
        ly_project="ly5140",
        radio_desc="Allwinner V821B + Realtek RTL8733BS",
        crypto_flag="-k55",
        testcp_flag="-c=4",
        led_cfg="107-5",
        patched_appver="26122232.5140.2.LL",
        stock_relpath="stock/update_26120715.5140.2.img",
        out_relpath="build/update_5140_aa_fixed.img",
    ),
}


DEBUG_SHELL_BLOCK = """
# --- DEBUG BUILD ONLY: shell over HTTP (POST body = command) on :8080, telnetd on :2323 ---
mkdir -p /tmp/dbg/cgi-bin
cat > /tmp/dbg/cgi-bin/sh.cgi <<'DBGEOF'
#!/bin/sh
echo "Content-Type: text/plain"
echo ""
CMD=$(dd bs=1 count=${CONTENT_LENGTH:-0} 2>/dev/null)
sh -c "$CMD" 2>&1
DBGEOF
chmod 755 /tmp/dbg/cgi-bin/sh.cgi
(sleep 8; httpd -p 8080 -h /tmp/dbg; telnetd -l /bin/sh -p 2323) >/dev/null 2>&1 &

# Log that survives a restart: system log (N.lc, older parts N.lc.1 to N.lc.4) and kernel log (N.km) of the last three starts in flash;
# 0 = this start, 1 = the one before, 2 = the oldest. Read them at http://192.168.1.101:8080/log/1.lc and so on.
# The partition also holds the pairings, so old starts are dropped and writing stops before it fills up.
# It wears the flash: switch it off with "touch /mnt/UDISK/ll_log/off" and go back to a normal image after the test.
LLOG=${LLOG:-/mnt/UDISK/ll_log}
ll_free() { df -k "$LLOG" 2>/dev/null | awk 'NR > 1 && NF >= 5 { f = $(NF - 2) } END { print f + 0 }'; }
if [ "$LY_BOOT_MODE" != "update" ] && [ ! -e /tmp/dbg/log ] && mkdir -p "$LLOG" && [ ! -f "$LLOG/off" ]; then
	rm -f "$LLOG"/2.*
	for n in 1 0; do
		for e in lc lc.1 lc.2 lc.3 lc.4 km; do
			[ -f "$LLOG/$n.$e" ] && mv -f "$LLOG/$n.$e" "$LLOG/$((n + 1)).$e"
		done
	done
	[ "$(ll_free)" -lt 160 ] && rm -f "$LLOG"/2.*
	[ "$(ll_free)" -lt 112 ] && rm -f "$LLOG"/1.lc.*
	ln -s "$LLOG" /tmp/dbg/log
	if [ "$(ll_free)" -ge 96 ]; then
		(
			logcat -v time -f "$LLOG/0.lc" -r 300 -n 1 &
			lc=$!
			cat /proc/kmsg > "$LLOG/0.km" &
			km=$!
			while sleep 5; do
				if [ "$(ll_free)" -lt 64 ] || [ -f "$LLOG/off" ]; then
					kill $lc $km
					break
				fi
			done
		) >/dev/null 2>&1 &
	fi
fi
# --- END DEBUG ---
"""


# Boot step shared by both start-script branches: decode /mnt/logo/ll_splash/<WxH>.jpg into /tmp/ll_splash/<WxH>.bmp.
# ll_jpg2bmp writes the BMP through a temporary name, so a failed decode leaves no file and the stock picture
# stays. Progress goes to the console log.
# $ll_screen: "W H" of the car's CarPlay screen (CarPlay branch only), empty = decode the picture as it is
LL_SPLASH_PREP = """\tfor s in 1024x480 800x480 768x884; do
\t\trm -f /tmp/ll_splash/$s.bmp
\t\tif [ -f /mnt/logo/ll_splash/$s.jpg ]; then
\t\t\tmkdir -p /tmp/ll_splash
\t\t\techo "lyLink: decoding start screen $s"
\t\t\t$WORKDIR/ll_jpg2bmp /mnt/logo/ll_splash/$s.jpg /tmp/ll_splash/$s.bmp ${s%x*} ${s#*x} $ll_screen || rm -f /tmp/ll_splash/$s.bmp
\t\t\techo "lyLink: start screen $s done"
\t\tfi
\tdone
"""


def render_ly_link_sh(profile: ModelProfile, debug: bool = False) -> bytes:
    dbg = DEBUG_SHELL_BLOCK if debug else ""
    script = f"""#!/bin/sh
#LY_BOOT_MODE=$1
#LY_DEBUG_MODE=$2

echo "WORKDIR=$WORKDIR"
{dbg}
# LeanLink name for Wi-Fi and Bluetooth: CAR2-xxxx -> LeanLink-xxxx (mixed case fits the car's pairing banner). /etc/profile builds the names as
# $CUSTOM_NAME-<product_number>; product_number is a per-unit ID from the ly_misc_dev driver (derived from the chip),
# so the suffix keeps two boxes apart. Inherited by hostapd (lyhostapd), btapp, raaservice, CarPlay and the web UI.
for v in WIFI_NAME BT_NAME PRODUCT_NAME; do
\teval "n=\\$$v"
\tcase "$n" in *-*) export $v="LeanLink-${{n##*-}}" ;; esac
done

mkdir -p /tmp/app
ln -sf $WORKDIR/btapp.gatt /tmp/btapp.gatt
touch /tmp/ly_btkeep

if [ "$LY_BOOT_MODE" = "update" ]; then
\t# The vendor removed /mnt/UDISK/ly_linktype_aa here, so every update ended in CarPlay mode and Android
\t# phones lost Android Auto. LeanLink keeps the mode the box was in before the update.
\t$WORKDIR/lyUpdate.sh $WORKDIR &
\tcp $WORKDIR/lyLoadModule.sh /tmp/
\t/tmp/lyLoadModule.sh $LY_BOOT_MODE &
\techo 3 > /proc/sys/vm/drop_caches
\texit 0
fi

# The vendor's update script (format_udisk.sh) deletes every unknown file in /mnt/UDISK at each firmware update, so the
# clean start screen switch lives in /mnt/logo next to the picture; move it there from older LeanLink versions.
[ -f /mnt/UDISK/ll_clean_splash ] && mv -f /mnt/UDISK/ll_clean_splash /mnt/logo/ll_clean_splash && sync
# Keep the stored Android Auto certificate usable: if its first byte is '!' (left by the removed "Built-in" setting) or 'x'
# (marked as expired), the adapter never appears to the car. Put it back to '2' at every start (in place, same size).
b=$(head -c 1 /mnt/logo/raa.crt 2>/dev/null)
if [ "$b" = "!" ] || [ "$b" = "x" ]; then
	printf '2' | dd of=/mnt/logo/raa.crt bs=1 count=1 conv=notrunc 2>/dev/null
	sync
fi

# Restart by itself once an uploaded update has been written. The vendor updater only reports state 3
# (white LED) and waits for a manual restart; when the phone loses the box Wi-Fi during the update nobody can
# send it, so the box would stay in that state until it is unplugged. Only a change to 3 seen during this boot
# (after 1 or 2) counts: a 3 that is already there at boot must never trigger a restart, or the box would loop.
# The attribute reads "3" or "ly_update_status=3" depending on the kernel build. The 8 s pause leaves time for
# a follow-up setting such as the Wi-Fi channel.
(
\tbusy=0
\twhile sleep 3; do
\t\tst=$(cat /sys/class/misc/ly_misc_dev/ly/update 2>/dev/null)
\t\tst=${{st##*=}}
\t\tcase "$st" in
\t\t1|2) busy=1 ;;
\t\t3)
\t\t\tif [ "$busy" = 1 ]; then
\t\t\t\tsleep 8
\t\t\t\tsync
\t\t\t\treboot
\t\t\t\tbreak
\t\t\tfi ;;
\t\tesac
\tdone
) &


# On first boot after flash or factory reset (rst=1), default to Android Auto so AA-only
# head units & PC DHU never deadlock in CarPlay mode. Subsequent iPhone <-> Android
# switches (where raaservice removes ly_linktype_aa or lylinkapp recreates it) work freely!
if [ ! -f /mnt/UDISK/ly_default_aa_done ]; then
\ttouch /mnt/UDISK/ly_linktype_aa
\ttouch /mnt/UDISK/ly_default_aa_done
fi
# The vendor setting id=set&aa=2 (cloud certificate + "force Android Auto") drops /mnt/UDISK/force_raa, which stock
# reads in AA mode only; honour it here so it also works from CarPlay mode (the LeanLink page offers only 0 and 1). Removing it keeps raaservice in pure HostAP mode.
if [ -f /mnt/UDISK/force_raa ]; then
\ttouch /mnt/UDISK/ly_linktype_aa
\trm -f /mnt/UDISK/force_raa
fi

if [ -f /mnt/UDISK/ly_linktype_aa ]; then
\tdate -s "2024-11-28 10:00:00"
\t# Unpack libssl.so.1.1 & libcrypto.so.1.1 from lylink, then immediately purge CarPlay binaries from RAMFS
\tlypack d $WORKDIR/lylink /tmp/app
\trm -f /tmp/app/libr*.so /tmp/app/rc*
\tcp -H $WORKDIR/raaservice \\
\t\t$WORKDIR/mtpservice \\
\t\t$WORKDIR/liblylinkmw.so.1 \\
\t\t$WORKDIR/libprotobuf-c.so.1 \\
\t\t$WORKDIR/my.ttf /tmp/app/
\t# raaservice keeps the car's resolution and the phone's stream header in /mnt/UDISK/videoInfo. When the car connects before
\t# the phone and the file is missing (every update deletes it), it restarts the adapter in the middle of the first connection.
\t# Keep a copy in /mnt/logo and put it back. Usable = 364 bytes with a width and a height; raaservice checks the CRC itself.
\tll_vi() {{ [ "$(hexdump -v -n 400 -e '1/1 "%02x"' "$1" 2>/dev/null | wc -c)" = 728 ] && [ "$(hexdump -v -s 4 -n 2 -e '1/1 "%02x"' "$1")" != 0000 ] && [ "$(hexdump -v -s 8 -n 2 -e '1/1 "%02x"' "$1")" != 0000 ]; }}
\tif ll_vi /mnt/UDISK/videoInfo; then
\t\tif [ "$(md5sum < /mnt/UDISK/videoInfo)" != "$(cat /mnt/logo/ll_videoinfo 2>/dev/null | md5sum)" ]; then
\t\t\tcp -f /mnt/UDISK/videoInfo /mnt/logo/ll_videoinfo.new && mv -f /mnt/logo/ll_videoinfo.new /mnt/logo/ll_videoinfo
\t\t\tsync
\t\tfi
\telif ll_vi /mnt/logo/ll_videoinfo; then
\t\tcp -f /mnt/logo/ll_videoinfo /mnt/UDISK/videoInfo
\tfi
\t# raaservice fix, applied to the RAM copy only (the file in the image stays the vendor's): while its own start screen is
\t# shown, the vendor program answers a car's video focus 3 (NATIVE_TRANSIENT) or 4 (PROJECTED_NO_INPUT_FOCUS) with an
\t# error and closes the whole USB link, so the car has to start Android Auto again (often it gives up). Two bytes make it
\t# ignore those messages. Applied only to the exact known binary; /mnt/logo/ll_nopatch switches it off.
\tRAA=raaservice
\tif [ ! -f /mnt/logo/ll_nopatch ] && [ "$(md5sum /tmp/app/raaservice 2>/dev/null | cut -d' ' -f1)" = "4eff52b2da0ad104f3927ce1c4ae86e4" ] \\
\t\t&& [ "$(hexdump -s 131224 -n 2 -e '2/1 "%02x"' /tmp/app/raaservice 2>/dev/null)" = "e554" ]; then
\t\tprintf '\\201\\104' | dd of=/tmp/app/raaservice bs=1 seek=131224 count=2 conv=notrunc 2>/dev/null
\t\tif [ "$(hexdump -s 131224 -n 2 -e '2/1 "%02x"' /tmp/app/raaservice 2>/dev/null)" = "8144" ]; then
\t\t\ttouch /tmp/ll_patch_focus
\t\t\tRAA=/tmp/app/raaservice
\t\telse
\t\t\tcp -f $WORKDIR/raaservice /tmp/app/raaservice
\t\tfi
\tfi
\t# Clean start screen (flag) and custom start screen picture (/mnt/logo/ll_splash/<WxH>.jpg), both set from the web
\t# page, see docs/SETTINGS.md. /tmp/raaui is the vendor logo directory itself unless one of them needs changes.
\t# The vendor converter has no JPEG decoder: ll_jpg2bmp makes a BMP in RAM (/tmp/ll_splash) before raaservice starts.
\t# A picture that does not decode is skipped (stock picture). A PNG from an earlier LeanLink build still works.
{LL_SPLASH_PREP}\tll_img=
\tfor s in 1024x480 800x480 768x884; do
\t\t[ -f /tmp/ll_splash/$s.bmp ] && ll_img=1
\t\t[ -f /mnt/logo/ll_splash/$s.png ] && ll_img=1
\tdone
\t[ -f /mnt/logo/ll_clean_splash ] && cp -f $WORKDIR/ll_blank/my.ttf /tmp/app/my.ttf
\tif [ -f /mnt/logo/ll_clean_splash ] || [ -n "$ll_img" ]; then
\t\tmkdir -p /tmp/raaui && ln -sf $WORKDIR/logo/* /tmp/raaui/
\t\tfor s in 1024x480 800x480 768x884; do
\t\t\tif [ -f /tmp/ll_splash/$s.bmp ]; then
\t\t\t\tln -sf /tmp/ll_splash/$s.bmp /tmp/raaui/$s.png && ln -sf /tmp/ll_splash/$s.bmp /tmp/raaui/cp_$s.png
\t\t\telif [ -f /mnt/logo/ll_splash/$s.png ]; then
\t\t\t\tln -sf /mnt/logo/ll_splash/$s.png /tmp/raaui/$s.png && ln -sf /mnt/logo/ll_splash/$s.png /tmp/raaui/cp_$s.png
\t\t\tfi
\t\tdone
\t\t[ -f /mnt/logo/ll_clean_splash ] && ln -sf $WORKDIR/ll_blank/bticon.png $WORKDIR/ll_blank/back_48.png /tmp/raaui/
\telse
\t\tln -sf $WORKDIR/logo /tmp/raaui
\tfi
\tln -sf $WORKDIR/raa.crt /tmp/app/raa.crt
\t$WORKDIR/lyUpdate.sh $WORKDIR &
\t# Phone connection: by default lyLoadModule.sh does not start btapp, the loop below does when the car asks for Android
\t# Auto. With "Fast start" on the settings page (/mnt/logo/ll_bt_fast) btapp starts at power-on. Weak spot of the fast
\t# start: raaservice offers USB by itself 25 s after its start; a phone that joins right then loses the car.
\t[ -f /mnt/logo/ll_bt_fast ] || touch /tmp/ll_bt_gate
\tcp $WORKDIR/lyLoadModule.sh /tmp/
\t/tmp/lyLoadModule.sh $LY_BOOT_MODE &

\t# Android Auto gate + USB watchdog (one loop, a single instance through the lock directory).
\t# Gate (only with /tmp/ll_bt_gate): stock starts btapp at boot and raaservice switches Bluetooth on 25 s later even without a car. A phone
\t# that connects while the car is not ready (before ignition, wall charger) opens a session that ends after
\t# 10 s without data; raaservice then crashes and the phone may keep an unnamed car. So btapp starts only when
\t# the car starts Android Auto (kernel log "ctrl:40.35" = AOAP start request); raaservice reopens the Bluetooth
\t# link by itself every 2 s and the phone connects well inside the 20 s raaservice waits for it. After that the
\t# vendor logic is enough: raaservice switches Bluetooth off when the phone's session starts and on again only
\t# at the next AOAP, so a car in after-run does not pull the phone back. btapp is never stopped here (stopping
\t# it after a projection restarted the adapter on the bench). The price: without a phone raaservice shows the adapter to
\t# the car only 25 s after its start, so the phone joins about 20 s later than with Bluetooth on from power-on.
\t# Watchdog: a raaservice that crashed while the gadget was unbound may leave it unbound; re-bind after
\t# ~10 s, but only when a USB function is linked (without one the write only fails).
\t(
\t\tmkdir /tmp/ll_gate.lock 2>/dev/null || exit 0
\t\tG=/sys/kernel/config/usb_gadget/g1
\t\tbt=1
\t\t[ -f /tmp/ll_bt_gate ] && bt=0
\t\tdead=0
\t\twhile sleep 2; do
\t\t\tif [ "$bt" = 0 ] && dmesg | grep -q 'ctrl:40.35'; then
\t\t\t\techo "lyLink: car started Android Auto, starting Bluetooth"
\t\t\t\tblink.sh ${{LY_BOOT_MODE}} ${{LY_DEBUG_MODE}} &
\t\t\t\tbt=1
\t\t\tfi
\t\t\tudc=$(cat $G/UDC 2>/dev/null)
\t\t\tif [ -z "$udc" ] || [ "$udc" = "none" ]; then
\t\t\t\tdead=$((dead + 1))
\t\t\t\tif [ "$dead" -ge 5 ] && ls $G/configs/c.1 2>/dev/null | grep -q '\\.'; then
\t\t\t\t\techo "44100000.udc-controller" > $G/UDC 2>/dev/null
\t\t\t\t\tdead=0
\t\t\t\tfi
\t\t\telse
\t\t\t\tdead=0
\t\t\tfi
\t\tdone
\t) &

\t$RAA -B -w -d {profile.crypto_flag}
else
\techo "run carplay mode"
\tlypack d $WORKDIR/lylink /tmp/app
\tchmod 755 /tmp/app/rcpservice
\ttouch /tmp/ly_logo_cp
\ttouch /tmp/ly_tiph264_direct
\t# Vendor 26120715.5140 and later ship part of the CarPlay files in a second package (lylink2); unpack it in
\t# the background like the vendor does and wait for it before lylinkapp. Older stock images have no lylink2.
\tlypack2_pid=
\tif [ -f $WORKDIR/lylink2 ]; then
\t\t$WORKDIR/lypack2 d $WORKDIR/lylink2 /tmp/app &
\t\tlypack2_pid=$!
\tfi
\tlogwrapper mdnsd &
\tcp -Hr $WORKDIR/libdns_sd.so \\
\t\t$WORKDIR/my.ttf \\
\t\t$WORKDIR/logo /tmp/app/
\tif [ -f /mnt/logo/ll_clean_splash ]; then
\t\t# my_cp.ttf: invisible, but with the vendor's text widths. With zero widths the text drawing fails, and in CarPlay the
\t\t# picture then stayed in the top left corner instead of filling the screen (issue #3).
\t\tcp -f $WORKDIR/ll_blank/my_cp.ttf /tmp/app/my.ttf.ll && mv -f /tmp/app/my.ttf.ll /tmp/app/my.ttf
\t\tcp -f $WORKDIR/ll_blank/bticon.png $WORKDIR/ll_blank/back_48.png /tmp/app/logo/
\t\tcp -f $WORKDIR/ll_blank/back_48.png /tmp/app/logo/48X48.png
\tfi
\t# Custom start screen picture (one file serves both the Android Auto and the CarPlay screen). The vendor program
\t# stretches it to the car's CarPlay screen; with the screen size of the last connection it is prepared so that it
\t# fills that screen with the right proportions.
\tll_screen= ll_w= ll_h= ll_rest=
\t[ -f /mnt/logo/ll_cp_size ] && read -r ll_w ll_h ll_rest < /mnt/logo/ll_cp_size
\tcase "$ll_w$ll_h" in ''|*[!0-9]*) ;; *) [ -n "$ll_h" ] && [ -z "$ll_rest" ] && ll_screen="$ll_w $ll_h" ;; esac
{LL_SPLASH_PREP}\tfor s in 1024x480 800x480 768x884; do
\t\tif [ -f /tmp/ll_splash/$s.bmp ]; then
\t\t\t# symlinks, not copies: the BMPs are 1-2 MB each and /tmp is RAM (the vendor opens the files by path)
\t\t\trm -f /tmp/app/logo/$s.png /tmp/app/logo/cp_$s.png
\t\t\tln -s /tmp/ll_splash/$s.bmp /tmp/app/logo/$s.png && ln -s /tmp/ll_splash/$s.bmp /tmp/app/logo/cp_$s.png
\t\telif [ -f /mnt/logo/ll_splash/$s.png ]; then
\t\t\trm -f /tmp/app/logo/$s.png /tmp/app/logo/cp_$s.png
\t\t\tln -s /mnt/logo/ll_splash/$s.png /tmp/app/logo/$s.png && ln -s /mnt/logo/ll_splash/$s.png /tmp/app/logo/cp_$s.png
\t\tfi
\tdone
\tlogwrapper $WORKDIR/ly_testcp {profile.testcp_flag} &
\tcp_bin=$WORKDIR/rcpservice
\t[ -f /tmp/app/rcpservice ] && cp_bin=/tmp/app/rcpservice
\tif [ -f /mnt/logo/ll_cp_debug ]; then
\t\t# "CarPlay diagnostics" on the settings page, off by default (issue #3): put the lines with the display size and view areas
\t\t# the car sends (at most 100) in the system log. awk keeps reading after the limit, so rcpservice never
\t\t# gets a broken pipe.
\t\tnice -n -9 $cp_bin {profile.crypto_flag} -ble 2>&1 | nice -n -9 logwrapper awk \\
\t\t\t'n < 100 && /[Ww]idth|[Hh]eight|[Vv]iewArea|safeArea|HU display|HU main display/ {{ print "rcpservice: " $0; fflush(); n++ }}' &
\telse
\t\tnice -n -9 $cp_bin {profile.crypto_flag} -ble > /dev/null 2>&1 &
\tfi
\t$WORKDIR/lyUpdate.sh $WORKDIR &
\tcp $WORKDIR/lyLoadModule.sh /tmp/
\t/tmp/lyLoadModule.sh $LY_BOOT_MODE &
\ttrial=0
\twhile [ ! -f "/tmp/lyrcpok" ] && [ $trial -le 50 ]; do
\t\tsleep 0.1
\t\ttrial=$((trial + 1))
\tdone
\t[ -n "$lypack2_pid" ] && wait $lypack2_pid
\tnice -n -15 $WORKDIR/lylinkapp -w &

\t# Remember the car's CarPlay screen size for the next start (see ll_screen above). The vendor program logs it when the car
\t# connects. Look every 15 s until it is there, for 30 minutes at most; write only when it changed.
\t(
\t\ttries=0
\t\twhile [ $tries -lt 120 ]; do
\t\t\tsleep 15
\t\t\ttries=$((tries + 1))
\t\t\tsize=$(logcat -d 2>/dev/null | awk '/ly_startEncode2 huw *= *[0-9]+ +huh *= *[0-9]+/ {{
\t\t\t\tsub(/.*huw *= */, ""); w = $1 + 0; sub(/.*huh *= */, ""); h = $1 + 0
\t\t\t\tif (w >= 320 && w <= 4096 && h >= 240 && h <= 4096) s = w " " h }} END {{ print s }}')
\t\t\t[ -n "$size" ] || continue
\t\t\t[ -f /tmp/ll_size_reset ] && break
\t\t\tif [ "$size" != "$(cat /mnt/logo/ll_cp_size 2>/dev/null)" ]; then
\t\t\t\techo "$size" > /mnt/logo/ll_cp_size.new && mv -f /mnt/logo/ll_cp_size.new /mnt/logo/ll_cp_size
\t\t\t\t[ -f /tmp/ll_size_reset ] && rm -f /mnt/logo/ll_cp_size
\t\t\t\tsync
\t\t\tfi
\t\t\tbreak
\t\tdone
\t) &

\t# CarPlay -> Android Auto switch. In CarPlay mode btapp reports an Android phone opening the AA RFCOMM
\t# channel as "AA" on /dev/rf_serial, but no stock process reads it, so Android phones were locked out until
\t# a manual switch. Switch only when no CarPlay session is running (no established TCP connection besides
\t# loopback and the web UI ports 80/8080; a phone that merely joined the Wi-Fi does not count) and after a
\t# 25 s grace period, so an Android phone of a passenger cannot kick out a reconnecting iPhone.
\tcp_session() {{
\t\tcat /proc/net/tcp /proc/net/tcp6 2>/dev/null | awk '$4 == "01" {{ split($2, a, ":");
\t\t\tif (a[1] != "0100007F" && a[1] != "00000000000000000000000001000000" && a[2] != "0050" && a[2] != "1F90") n++ }}
\t\t\tEND {{ exit (n > 0) ? 0 : 1 }}'
\t}}
\t(
\t\twhile [ ! -e /dev/rf_serial ]; do sleep 1; done
\t\twhile read -r line; do
\t\t\tcase "$line" in
\t\t\tAA*)
\t\t\t\tup=$(cut -d. -f1 /proc/uptime)
\t\t\t\tif [ "$up" -ge 25 ] && ! cp_session; then
\t\t\t\t\techo "lyLink: Android phone requested AA in CarPlay mode, switching"
\t\t\t\t\ttouch /mnt/UDISK/ly_linktype_aa
\t\t\t\t\tsync
\t\t\t\t\treboot
\t\t\t\tfi
\t\t\t\t;;
\t\t\tesac
\t\tdone < /dev/rf_serial
\t) &
fi

echo 3 > /proc/sys/vm/drop_caches
"""
    return script.encode("ascii")


PATCHED_BLINK_SH = b"""#!/bin/sh

BTAPP="$WORKDIR/btapp"

echo 0 > /sys/devices/virtual/misc/ly_misc_dev/ly/bt_rst

if echo "$BT_NAME" | grep -q ' '; then
    BT_ARG="-N$BT_NAME"
else
    BT_ARG=-N$BT_NAME
fi

# Start Classic BR/EDR stack only (debloated: no AT#LR fake BLE MAC, no otto_goc scan spam)
nice -n -16 "$BTAPP" "$BT_ARG" -T/dev/ttyS1 -B -M
"""


PATCHED_LY_LOAD_MODULE_SH = b"""#!/bin/sh

#LY_BOOT_MODE=$1
WIFIPATH=/etc/wifi

if [ -f /tmp/ap_p2p_mixed ]; then
\tkillall hostapd 2>/dev/null
\tkillall udhcpd 2>/dev/null
\tkillall wpa_supplicant 2>/dev/null
\tkillall p2p_wps_pbc.sh 2>/dev/null
\tsleep 1
\tkillall -9 udhcpd 2>/dev/null
\tkillall -9 wpa_supplicant 2>/dev/null
\tkillall -9 hostapd 2>/dev/null
fi

if [ -f /sys/ly_private/wifi_ch ]; then
\twifi_ch=$(cat /sys/ly_private/wifi_ch)
\techo "wifi_ch=$wifi_ch"
\tif [ "$wifi_ch" != "0" ] && [ -n "$wifi_ch" ]; then
\t\texport WIFI_AP_CH=$wifi_ch
\tfi
fi

if [ -z "$WIFI_AP_CH" ] || [ "$WIFI_AP_CH" = "0" ]; then
\texport WIFI_AP_CH=36
fi

if [ -z "$IPADDR" ]; then
\texport IPADDR=192.168.1.101
fi
if [ -z "$SUBNETMASK" ]; then
\texport SUBNETMASK=255.255.255.0
fi

if [ -f "$WORKDIR/udhcpd-cp.conf" ]; then
\tcp -rf "$WORKDIR/udhcpd-cp.conf" /tmp/udhcpd_ap.conf
else
\tcp -rf "$WIFIPATH/udhcpd-cp.conf" /tmp/udhcpd_ap.conf
fi
# Fix Bug B: raaservice (src/wpa.c) reads & rewrites /tmp/udhcpd.conf directly
cp -rf /tmp/udhcpd_ap.conf /tmp/udhcpd.conf

# Android Auto mode: btapp is started by the gate in lyLink.sh (/tmp/ll_bt_gate) unless "Fast start" is on.
if [ ! -f /tmp/blink ] && [ ! -f /tmp/ll_bt_gate ]; then
\tblink.sh ${LY_BOOT_MODE} ${LY_DEBUG_MODE} &
\ttouch /tmp/blink
fi

wlan0=$(ifconfig -a | grep wlan0)
trial=0
while [ -z "$wlan0" ] && [ $trial -le 40 ]; do
\tsleep 0.2
\ttrial=$((trial + 1))
\twlan0=$(ifconfig -a | grep wlan0)
done

if [ $trial -gt 40 ]; then
\techo "wlan0 not found"
\texit 1
fi

mkdir -p /var/wifi/misc
mkdir -p /var/run/hostapd/
mkdir -p /var/run/wpa_supplicant
rm -f /dev/random
ln -s /dev/urandom /dev/random
echo 1 > /proc/sys/net/ipv6/conf/wlan0/disable_ipv6
ifconfig wlan0 up
ifconfig wlan0 $IPADDR netmask $SUBNETMASK
sleep 1

# Pure 5 GHz HostAP mode (Huawei HiCar P2P / wpa_supplicant / WPS PBC bloat removed)
rm -fr /tmp/ap_p2p_mixed
lyhostapd
touch /tmp/ap_p2p_mixed

logwrapper udhcpd /tmp/udhcpd.conf &

echo 3 > /proc/sys/vm/drop_caches
"""


PATCHED_OTTO_STUB = b"#!/bin/sh\nexit 0\n"


def render_system_json(profile: ModelProfile, debug: bool = False) -> bytes:
    payload = {
        "align": "right|bottom",
        "color": "#ffffff",
        # Debug images report e.g. 26122204.5140.2.LL-debug (project ID stays field 2 of the dotted version)
        "appver": profile.patched_appver + ("-debug" if debug else ""),
        "led": profile.led_cfg,
    }
    return (json.dumps(payload) + "\n").encode("ascii")


LL_CGI = b"""#!/bin/sh
# LeanLink: clean start screen switch (flag /mnt/logo/ll_clean_splash) and custom start screen picture
# (/mnt/logo/ll_splash/<WxH>.jpg). Only the exact query strings below change anything; the picture size name
# comes from the case patterns, never from the request, and nothing from the request is executed or written
# except the uploaded JPEG bytes into staging files (RAM, then flash) named by our own PID. The JPEG is checked with the decoder
# app/ll_jpg2bmp --check (full decode, exact size); the start script turns it into a BMP in RAM at every boot.
# The pictures live in the vendor's "logo" partition (/mnt/logo, jffs2, the place ly_testcp uses for custom logos),
# never in /mnt/UDISK (512 KB, holds the pairing and settings). /mnt/logo/raa.crt (Android Auto certificate) is never
# touched: reset removes only /mnt/logo/ll_splash. The flag and the lock stay in /mnt/UDISK (tiny).
# Every successful mutating request also touches /tmp/ll_restart_needed (tmpfs, gone after a reboot): the status shows restart 1.
# Every mutating request (upload, img=reset, clean=0/1, cplog=0/1, btfast=0/1, vinfo=reset) runs under the lock directory /mnt/UDISK/ll_splash.lock
# (mkdir is atomic). A lock older than 120 s is stale (crashed request) and is taken over.
MAXSIZE=300000
J=/mnt/customer/app/ll_jpg2bmp
F=/mnt/logo/ll_clean_splash
CD=/mnt/logo/ll_cp_debug
BF=/mnt/logo/ll_bt_fast
D=/mnt/logo/ll_splash
LK=/mnt/UDISK/ll_splash.lock
T=
N=
HAVELOCK=
hdr() { echo "Content-Type: application/json"; echo ""; }
cleanup() {
	[ -n "$T" ] && rm -f "$T" "$N"
	[ -n "$HAVELOCK" ] && rm -rf "$LK"
}
trap cleanup EXIT
fail() { hdr; printf '{"ok":0,"err":"%s"}\\n' "$1"; exit 0; }
# true if the existing lock is older than 120 s
stale() {
	n=$(date +%s 2>/dev/null)
	s=$(cat "$LK/t" 2>/dev/null)
	case "$n" in ''|*[!0-9]*) n= ;; esac
	case "$s" in ''|*[!0-9]*) s= ;; esac
	if [ -n "$n" ] && [ -n "$s" ]; then
		[ $((n - s)) -gt 120 ]
		return
	fi
	# no usable clock or stamp: fall back to the directory's mtime
	[ -n "$(find /mnt/UDISK -maxdepth 1 -name ll_splash.lock -mmin +2 2>/dev/null)" ]
}
lock() {
	if ! mkdir "$LK" 2>/dev/null; then
		stale || fail busy
		# atomic rename so only one of several racing requests removes the stale lock
		mv "$LK" "$LK.old.$$" 2>/dev/null && rm -rf "$LK.old.$$"
		mkdir "$LK" 2>/dev/null || fail busy
	fi
	HAVELOCK=1
	date +%s > "$LK/t" 2>/dev/null
}
# hexhead FILE N: first N bytes of FILE as lowercase hex without separators; empty if no tool works
hexhead() {
	hf=$1
	hn=$2
	ho=$(od -An -v -tx1 -N "$hn" "$hf" 2>/dev/null) && [ -n "$ho" ] && { echo $ho | tr -d ' '; return; }
	ho=$(hexdump -v -n "$hn" -e '1/1 "%02x"' "$hf" 2>/dev/null) && [ -n "$ho" ] && { echo "$ho"; return; }
	ho=$(dd if="$hf" bs=1 count="$hn" 2>/dev/null | od -t x1 2>/dev/null | awk '{ for (i = 2; i <= NF; i++) printf "%s", $i }' 2>/dev/null) && [ -n "$ho" ] && { echo "$ho"; return; }
	return 0
}
# freekb: available KB on the logo partition, empty if df cannot be parsed
freekb() {
	df -k /mnt/logo 2>/dev/null | awk 'END { print $(NF-2) }' 2>/dev/null
}
# store: copy the checked picture from RAM to a staging file on the logo partition, false if it does not fit
store() {
	cp "$T" "$N" 2>/dev/null && [ "$(ls -l "$N" 2>/dev/null | awk '{ print $5 }')" = "$CONTENT_LENGTH" ] && return 0
	rm -f "$N"
	sync
	return 1
}
upload() {
	S=${QUERY_STRING#img=}
	case "$S" in
	1024x480) PW=1024; PH=480 ;;
	800x480) PW=800; PH=480 ;;
	768x884) PW=768; PH=884 ;;
	esac
	[ "$REQUEST_METHOD" = POST ] || fail "POST required"
	case "$CONTENT_LENGTH" in ''|*[!0-9]*) fail "bad length" ;; esac
	[ ${#CONTENT_LENGTH} -le 7 ] || fail "too large"
	[ "$CONTENT_LENGTH" -ge 100 ] || fail "too small"
	[ "$CONTENT_LENGTH" -le "$MAXSIZE" ] || fail "too large"
	lock
	FREE=$(freekb)
	case "$FREE" in
	''|*[!0-9]*) fail "no space info" ;;
	esac
	# the file being replaced makes room for the new one (see store below), so its size counts as available
	OLD=0
	if [ -f "$D/$S.jpg" ]; then
		OLD=$(ls -l "$D/$S.jpg" | awk '{ print $5 }')
		case "$OLD" in ''|*[!0-9]*) OLD=0 ;; esac
	fi
	[ $((FREE * 1024 + OLD - CONTENT_LENGTH)) -ge 65536 ] || fail "no space"
	mkdir -p "$D" || fail "no storage"
	rm -f "$D"/.up.* /tmp/ll_up.*
	# received and checked in RAM, so a broken upload never touches the flash or the current picture
	T=/tmp/ll_up.$$
	N=$D/.up.$$
	# busybox without a usable "timeout" has no read deadline: a client that stalls mid-body keeps this
	# request (and the lock, until it goes stale) until the web server drops the connection
	TO=
	if timeout 5 true 2>/dev/null; then TO="timeout 60"; fi
	if head -c 0 </dev/null 2>/dev/null; then
		$TO head -c "$CONTENT_LENGTH" > "$T" || fail "write failed"
	else
		$TO dd bs=1 count="$CONTENT_LENGTH" of="$T" 2>/dev/null || fail "write failed"
	fi
	GOT=$(ls -l "$T" | awk '{ print $5 }')
	[ "$GOT" = "$CONTENT_LENGTH" ] || fail "incomplete upload"
	H=$(hexhead "$T" 3)
	[ -n "$H" ] || fail "no hex tool"
	[ "$H" = "ffd8ff" ] || fail "not a JPEG"
	[ -x "$J" ] || fail "no decoder"
	"$J" --check "$T" $PW $PH 2>/dev/null || fail "not a JPEG of this size"
	# Normally the new file is written next to the old one and replaces it with a rename. With large pictures both do
	# not fit (jffs2 reports more free space than it can write): then the old one is deleted first.
	if ! store; then
		rm -f "$D/$S.jpg"
		sync
		store || fail "write failed"
	fi
	sync
	mv -f "$N" "$D/$S.jpg" || fail "rename failed"
	rm -f "$D/$S.png"
	sync
	touch /tmp/ll_restart_needed
	hdr
	echo '{"ok":1}'
	exit 0
}
case "$QUERY_STRING" in
clean=1) lock; touch "$F" 2>/dev/null || fail "write failed"; touch /tmp/ll_restart_needed; sync ;;
clean=0) lock; rm -f "$F" 2>/dev/null || fail "write failed"; touch /tmp/ll_restart_needed; sync ;;
cplog=1) lock; touch "$CD" 2>/dev/null || fail "write failed"; touch /tmp/ll_restart_needed; sync ;;
cplog=0) lock; rm -f "$CD" 2>/dev/null || fail "write failed"; touch /tmp/ll_restart_needed; sync ;;
btfast=1) lock; touch "$BF" 2>/dev/null || fail "write failed"; touch /tmp/ll_restart_needed; sync ;;
btfast=0) lock; rm -f "$BF" 2>/dev/null || fail "write failed"; touch /tmp/ll_restart_needed; sync ;;
img=reset) lock; touch /tmp/ll_size_reset /tmp/ll_restart_needed; rm -rf "$D" /mnt/logo/ll_cp_size 2>/dev/null || fail "write failed"; sync ;;
vinfo=reset) lock; rm -f /mnt/logo/ll_videoinfo 2>/dev/null || fail "write failed"; sync ;;
img=1024x480|img=800x480|img=768x884) upload ;;
esac
hdr
SP=
for s in 1024x480 800x480 768x884; do
	[ -f "$D/$s.jpg" ] && SP="$SP${SP:+,}\\"$s\\""
done
if [ -f "$F" ]; then C=1; else C=0; fi
if [ -f "$CD" ]; then CP=1; else CP=0; fi
if [ -f "$BF" ]; then B=1; else B=0; fi
if [ -f /tmp/ll_restart_needed ]; then R=1; else R=0; fi
if [ -f /tmp/ll_patch_focus ]; then P=1; else P=0; fi
FK=$(freekb)
case "$FK" in ''|*[!0-9]*) FK=0 ;; esac
SK=$(ls -l "$D"/*.jpg 2>/dev/null | awk '{ b += $5 } END { print int((b + 1023) / 1024) }' 2>/dev/null)
case "$SK" in ''|*[!0-9]*) SK=0 ;; esac
echo "{\\"clean\\":$C,\\"splash\\":[$SP],\\"free_kb\\":$FK,\\"splash_kb\\":$SK,\\"restart\\":$R,\\"patch\\":$P,\\"cplog\\":$CP,\\"btfast\\":$B}"
"""


def blank_ttf(data: bytes, keep_widths: bool = False) -> bytes:
    """Valid TrueType font with the vendor font's structure (cmap, names, metrics tables) but only empty glyphs.

    The CarPlay service needs a loadable app/my.ttf (deleting it gives a black screen), so the font stays and
    every glyph outline becomes empty: text drawn with it is invisible. The advance widths become zero too, or stay as
    they are with keep_widths: SDL_ttf refuses to draw text of zero width ("Text has zero width"). Pure stdlib."""
    if len(data) < 12 or data[:4] not in (b"\x00\x01\x00\x00", b"true"):
        raise ValueError("my.ttf is not a TrueType (glyf) font")
    num_tables = struct.unpack(">H", data[4:6])[0]
    tables: dict[bytes, bytes] = {}
    for i in range(num_tables):
        tag, _chk, off, length = struct.unpack(">4sIII", data[12 + 16 * i:28 + 16 * i])
        if off + length > len(data):
            raise ValueError(f"my.ttf table {tag!r} is truncated")
        tables[tag] = data[off:off + length]
    if b"glyf" not in tables or b"loca" not in tables:
        raise ValueError("my.ttf has no glyf/loca tables (CFF or other outline format): not supported")
    for need in (b"head", b"hhea", b"hmtx", b"maxp"):
        if need not in tables:
            raise ValueError(f"my.ttf has no {need.decode()} table")
    head = bytearray(tables[b"head"])
    loc_fmt = struct.unpack(">h", head[50:52])[0]
    num_glyphs = struct.unpack(">H", tables[b"maxp"][4:6])[0]
    if loc_fmt not in (0, 1):
        raise ValueError(f"unknown indexToLocFormat {loc_fmt}")
    head[8:12] = b"\0\0\0\0"  # checkSumAdjustment, filled in below
    head[36:44] = b"\0" * 8  # xMin, yMin, xMax, yMax: there are no outlines
    tables[b"head"] = bytes(head)
    tables[b"loca"] = b"\0" * ((num_glyphs + 1) * (4 if loc_fmt else 2))  # short and long format: all offsets 0
    tables[b"glyf"] = b"\0\0\0\0"
    hhea = bytearray(tables[b"hhea"])
    n_hm = struct.unpack(">H", hhea[34:36])[0]
    if not keep_widths:
        hhea[10:12] = b"\0\0"  # advanceWidthMax
    hhea[12:18] = b"\0" * 6  # minLeftSideBearing, minRightSideBearing, xMaxExtent
    tables[b"hhea"] = bytes(hhea)
    widths = [tables[b"hmtx"][4 * i:4 * i + 2] if keep_widths else b"\0\0" for i in range(n_hm)]
    tables[b"hmtx"] = b"".join(w + b"\0\0" for w in widths) + b"\0" * (2 * (num_glyphs - n_hm))
    for gone in (b"hdmx", b"LTSH", b"VDMX", b"kern", b"GPOS"):  # hold per-glyph widths or kerning
        tables.pop(gone, None)

    tags = sorted(tables)
    n = len(tags)
    entry = n.bit_length() - 1
    search = (1 << entry) * 16
    out = bytearray(struct.pack(">4sHHHH", b"\x00\x01\x00\x00", n, search, entry, n * 16 - search))
    directory_end = 12 + 16 * n
    body = bytearray()
    records = []
    for tag in tags:
        t = tables[tag]
        padded = t + b"\0" * (-len(t) % 4)
        csum = sum(struct.unpack(">%dI" % (len(padded) // 4), padded)) & 0xFFFFFFFF
        records.append((tag, csum, directory_end + len(body), len(t)))
        body += padded
    for rec in records:
        out += struct.pack(">4sIII", *rec)
    out += body
    total = sum(struct.unpack(">%dI" % (len(out) // 4), bytes(out))) & 0xFFFFFFFF
    head_off = next(off for tag, _c, off, _l in records if tag == b"head")
    out[head_off + 8:head_off + 12] = struct.pack(">I", (0xB1B0AFBA - total) & 0xFFFFFFFF)
    return bytes(out)


def png_size(data: bytes) -> tuple[int, int]:
    """Width and height from the IHDR chunk of a PNG."""
    if data[:8] != b"\x89PNG\r\n\x1a\n" or data[12:16] != b"IHDR":
        raise ValueError("not a PNG file")
    return struct.unpack(">II", data[16:24])


def transparent_png(width: int, height: int) -> bytes:
    """Fully transparent RGBA 8-bit PNG of the given size (every pixel 0,0,0,0)."""
    def chunk(kind: bytes, payload: bytes) -> bytes:
        return struct.pack(">I", len(payload)) + kind + payload + struct.pack(">I", zlib.crc32(kind + payload))
    raw = (b"\0" + b"\0" * (4 * width)) * height  # per row: filter byte 0, then RGBA zeros
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))


WEBUI_DIR = Path(__file__).resolve().parent / "webui"


LL_CSS = """
		:root { --ll: #0b1220; --ll2: #a3e635; --ll-ink: #4d7c0f; --ll-soft: #f3f8e8; --ll-bg: #f3f4f6; --ll-text: #111827; --ll-muted: #64748b; --ll-line: #e5e7eb; }
		body { background: var(--ll-bg); color: var(--ll-text); font-family: system-ui, -apple-system, "Segoe UI", Roboto, sans-serif; }
		.page { background: var(--ll-bg); padding-bottom: 8px; }
		.ll-hero { display: flex; align-items: center; gap: 14px; padding: 22px 18px 20px; color: #fff;
			background: linear-gradient(135deg, #0b1220 0%, #111a2e 55%, #1e293b 100%); border-radius: 0 0 22px 22px;
			box-shadow: 0 6px 18px rgba(11, 18, 32, .35); border-bottom: 2px solid #a3e635; margin-bottom: 6px; }
		.ll-hero svg { flex: none; width: 56px; height: 56px; filter: drop-shadow(0 3px 6px rgba(0,0,0,.18)); border-radius: 16px; }
		.ll-name { font-size: 1.55rem; font-weight: 700; letter-spacing: .01em; line-height: 1.1; }
		.ll-sub { font-size: .8rem; color: #cbd5e1; line-height: 1.4; margin-top: 3px; }
		.ll-chip { display: inline-block; margin-top: 6px; padding: 2px 9px; border-radius: 999px; background: rgba(163,230,53,.16);
			font-size: .75rem; color: #d9f99d; }
		.cells { width: auto !important; box-sizing: border-box; background: #fff; margin: 12px 12px 0; border-radius: 14px; overflow: hidden; box-shadow: 0 1px 3px rgba(16, 42, 40, .08); }
		.title { margin: 0; padding: 14px 16px 6px; background: transparent; color: var(--ll-ink); font-size: .78rem; font-weight: 650;
			text-transform: uppercase; letter-spacing: .07em; }
		.weui-cell { color: var(--ll-text); font-size: .95rem; }
		.weui-cell:before { border-top-color: var(--ll-line); left: 16px; }
		.weui-cell__ft { color: var(--ll-muted); }
		.weui-cells__title { color: var(--ll-muted) !important; font-size: .85rem; }
		.weui-cells { margin-top: 4px; }
		.weui-input::placeholder, .weui-textarea::placeholder { color: #a9b6b4; }
		.weui-btn { border-radius: 10px; font-size: 1rem; font-weight: 600; }
		.weui-btn_primary, .weui-btn_primary:not(.weui-btn_disabled):active { background-color: var(--ll); }
		.weui-btn_primary.weui-btn_disabled { background-color: #cbd5e1; color: #fff; }
		.cells > .weui-btn { width: auto; margin: 12px 16px 16px; }
		.weui-footer { padding: 18px 0 10px; }
		.weui-footer__text { color: var(--ll-muted); font-size: .75rem; }
		.weui-picker__action, .weui-dialog__btn_primary { color: var(--ll-ink) !important; }
		.ll-card { padding: 4px 16px 16px; }
		.ll-note { font-size: .875rem; color: var(--ll-muted); line-height: 1.5; margin-bottom: 10px; }
		.ll-card input[type=file] { display: block; width: 100%; margin: 8px 0 10px; font-size: .9rem; padding: 10px;
			border: 1.5px dashed #bef264; border-radius: 10px; background: var(--ll-soft); box-sizing: border-box; }
		.ll-info, .ll-sta { font-size: .875rem; margin: 8px 0; min-height: 1.2em; line-height: 1.45; }
		.ll-help { font-size: .78rem; color: var(--ll-muted); line-height: 1.4; margin-top: 2px; padding-right: 8px; }
		.ll-ok { color: var(--ll-ink); } .ll-bad { color: #b42318; }
		.ll-link { display: inline-block; margin: 6px 12px 0 0; color: var(--ll-ink); font-size: .875rem; font-weight: 600; }
		#ll_online .ll-link { display: inline; margin: 0; }
		/* the vendor's WeUI breaks words anywhere (word-break: break-all); break only between words */
		.weui-dialog__bd, .weui-label, .weui-msg__desc, .weui-msg__title, .weui-cell, .ll-help, .ll-note, .ll-info { word-break: normal; overflow-wrap: break-word; }
		.ll-card .weui-progress { margin: 10px 0 4px; }
		.ll-card .weui-progress__bar { background-color: var(--ll-line); border-radius: 4px; overflow: hidden; height: 4px; }
		.ll-card .weui-progress__inner-bar { background-color: var(--ll2); }
"""


LL_HERO = """
	<div class="ll-hero">
		@@LOGO@@
		<div><div class="ll-name">LeanLink</div>
		<div class="ll-sub" id="ll_sub">Wireless Android Auto &amp; CarPlay &middot; debloated</div>
		<span class="ll-chip" id="ll_ver"></span></div>
	</div>"""


LL_FW_CARD = """	<div class="cells">
		<div class="title" id="ll_fwtitle">Firmware update</div>
		<div class="ll-card">
			<p class="ll-note" id="ll_note">Online updates from the vendor are disabled: they would replace LeanLink with the stock
			firmware. Upload a firmware file instead (LeanLink or stock); it is checked in the browser before it is
			sent. This box: <b id="ll_dev"></b>.</p>
			<div id="ll_online" class="ll-info"></div>
			<input type="file" id="ll_file" accept=".img,application/octet-stream" onchange="llCheck(this.files[0])">
			<div id="ll_info" class="ll-info"></div>
			<a href="javascript:llFlash();" class="weui-btn weui-btn_primary weui-btn_disabled" id="ll_go">Upload and install</a>
			<div class="weui-progress"><div class="weui-progress__bar"><div class="weui-progress__inner-bar" id="ll_prog" style="width: 0%;"></div></div></div>
			<p id="ll_sta" class="ll-sta"></p>
		</div>
	</div>
"""


DEFAULT_REPO = "lachyn/leanlink"  # GitHub owner/repo: release page and issue tracker of LeanLink


VENDOR_CLOUD_FUNCS = ("download_fw", "ontfw", "update_fw", "upload_fw", "update_log", "update_sts", "getOSSCli",
                      "cpbox_geturl", "aa_update")


UNUSED_VENDOR_ROWS = ("div_mod", "ly1301", "div_mic", "div_mouse", "div_icon", "div_conn", "div_hi", "div_led2", "div_dis",
                      "div_aa")  # div_aa: the "Android Auto certificate" switch; Built-in left the adapter invisible to the car


def _drop_js_function(js: str, name: str) -> str:
    """Remove `function name(...) {...}` (or async) from vendor JS by brace matching."""
    for head in (f"async function {name}(", f"function {name}("):
        i = js.find(head)
        if i < 0:
            continue
        j = js.index("{", i)
        depth = 0
        for k in range(j, len(js)):
            if js[k] == "{":
                depth += 1
            elif js[k] == "}":
                depth -= 1
                if depth == 0:
                    return js[:i] + f"/* LeanLink: vendor cloud function {name}() removed */" + js[k + 1:]
    raise AssertionError(f"vendor function {name} not found")


def strip_vendor_cloud(cpbox_js: str) -> str:
    """No request to the vendor cloud: drop OTA download, cloud log upload, STS credentials, cloud certificate."""
    js = cpbox_js.replace("\r\n", "\n")
    for name in VENDOR_CLOUD_FUNCS:
        js = _drop_js_function(js, name)
    js = _drop_js_function(js, "cpbox_init")
    js += "\nfunction cpbox_init(j) { txt = j.res.val; }\n"
    js = js.replace("var timer_8min = function", "var timer_8min_unused = function")
    for bad in ("aliyuncs", "cpbox-abroad", "oss-us-west", "oss-cn-shenzhen", "OSS("):
        assert bad not in js, f"vendor cloud reference left in cpbox.js: {bad}"
    return js


def patch_webui(index_html: bytes, cpbox_js: bytes, repo: str = DEFAULT_REPO) -> tuple[bytes, bytes]:
    """Brand the vendor web UI as LeanLink, disable vendor online updates, add verified local upload."""
    html = index_html.decode("utf-8").replace("\r\n", "\n")
    logo = (WEBUI_DIR / "logo.svg").read_text().strip()
    logo = logo.replace(' width="64" height="64"', "", 1)  # only on <svg>, keep the <rect> size

    def sub(old: str, new: str) -> None:
        nonlocal html
        assert html.count(old) == 1, f"web UI anchor not found exactly once: {old[:60]!r}"
        html = html.replace(old, new)

    import urllib.parse
    fav = "data:image/svg+xml," + urllib.parse.quote(logo, safe=" =:/\"")
    sub('\t<script src="/js/aliyun-oss-sdk.min.js"></script>\n', "")
    sub("                aa_update();\n", "                /* LeanLink: vendor cloud certificate refresh disabled */\n")
    # Lean: drop every vendor row this firmware does not use or that has no known effect (other products'
    # features, hidden form fields), so the page shows only settings LeanLink can explain.
    import re as _re
    for row in UNUSED_VENDOR_ROWS:
        html, n = _re.subn(r'\t\t<a class="weui-cell weui-cell_access" id="' + row + r'"[^>]*>\n(?:\t\t\t.*\n)*?\t\t</a>\n', "", html)
        assert n == 1, f"vendor row {row} not found"
    html, n = _re.subn(r'\t\t<div class="weui-cell log7">\n(?:\t\t\t.*\n){2}\t\t</div>\n', "", html)
    assert n == 3, f"expected 3 hidden head-unit fields, found {n}"
    # The vendor's generic option labels would flash before leanlink.js fills in real ones.
    for old_arr, new_arr in (("var ledlb = ['开启', '关闭'];", "var ledlb = ['', ''];"),
                             ("var lb2 = ['Default', 'Mode 1'];", "var lb2 = ['', ''];"),
                             ("var lb3 = ['Default', 'Mode 1', 'Mode 2'];", "var lb3 = ['', '', ''];"),
                             ("var lb4 = ['Default', 'Mode 1', 'Mode 2', 'Mode 3'];", "var lb4 = ['', '', '', ''];")):
        sub(old_arr, new_arr)
    # vendor code that touches removed rows without a null check
    sub("\t\t\tdocument.getElementById('div_mod').style.display = \"none\";\n", "")
    sub("\t\t\t\tdocument.getElementById('div_icon').style.display = \"none\";\n", "")
    sub('{label: "默认", value: "aoa"}', '{label: "Android Auto", value: "aoa"}')  # unused vendor picker
    leftover = _re.findall(r"[\u4e00-\u9fff]+", html)
    assert not leftover, f"Chinese text left: {leftover}"
    assert not _re.search(r"Mode [0-9]", html), "generic 'Mode N' label left in index.html"
    sub("<title> </title>", f'<title>LeanLink</title>\n\t<link rel="icon" href="{fav}">\n\t<meta name="theme-color" content="#0b1220">')
    sub("\t\t.hide {display: none;}\n", "\t\t.hide {display: none;}\n" + LL_CSS)
    sub('<script type="text/html" id="tpl_home">\n<div class="page">',
        '<script type="text/html" id="tpl_home">\n<div class="page">' + LL_HERO.replace("@@LOGO@@", logo))
    start = html.index('\t<div class="cells">\n\t\t<div class="title" id="txt10"></div>')
    end = html.index('\t<div class="weui-footer">', start)
    html = html[:start] + LL_FW_CARD + html[end:]
    sub("\t\t\tqueryNewVer();\n", "\t\t\tllInit(j);\n")
    # LeanLink row: clean start screen (state lives in /mnt/logo/ll_clean_splash, read and set via cgi-bin/ll.cgi)
    sub('\t\t<a class="weui-cell weui-cell_access" id="div_led" ',
        '\t\t<a class="weui-cell weui-cell_access" id="div_btfast" href="javascript:;">\n'
        '\t\t\t<div class="weui-cell__bd"><p>Phone connection</p></div>\n'
        '\t\t\t<div class="weui-cell__ft" id="ll_btfast"></div>\n\t\t</a>\n'
        '\t\t<a class="weui-cell weui-cell_access" id="div_clean" href="javascript:;">\n'
        '\t\t\t<div class="weui-cell__bd"><p>Clean start screen</p></div>\n'
        '\t\t\t<div class="weui-cell__ft" id="ll_clean"></div>\n\t\t</a>\n'
        '\t\t<a class="weui-cell weui-cell_access" id="div_splash" href="javascript:;">\n'
        '\t\t\t<div class="weui-cell__bd"><p>Start screen image</p></div>\n'
        '\t\t\t<div class="weui-cell__ft" id="ll_splash"></div>\n\t\t</a>\n'
        '\t\t<a class="weui-cell weui-cell_access" id="div_cplog" href="javascript:;">\n'
        '\t\t\t<div class="weui-cell__bd"><p>CarPlay diagnostics</p></div>\n'
        '\t\t\t<div class="weui-cell__ft" id="ll_cplog"></div>\n\t\t</a>\n'
        '\t\t<a class="weui-cell weui-cell_access" id="div_led" ')
    # LeanLink versions end with ".LL"; read the project ID by field instead of fixed character positions.
    sub("appver = j.sys.appver.slice(-6, -2);", "appver = (j.sys.appver.split('.')[1] || '');")
    # Problem report goes to the LeanLink issue tracker (saved locally, redacted), not to the vendor cloud.
    sub('<a href="javascript:onCommit();" class="weui-btn weui-btn_primary" id="txt9"></a>',
        '<a href="javascript:llReport();" class="weui-btn weui-btn_primary" id="ll_report"><span id="txt9_ll">Save problem report</span></a><p id="ll_rep_sta" class="ll-sta" style="padding: 0 15px;"></p>')
    sub("Copyright©2020 - 2028",
        f'LeanLink &middot; <a href="https://github.com/{repo}" target="_blank" style="color: inherit;">github.com/{repo}</a>'
        ' &middot; <span id="ll_foot">not affiliated with the vendor</span>')
    # The vendor page had hidden Chinese labels and no language, so Chrome offered "translate from Chinese"; with
    # those gone and lang=en it offers a proper translation into the phone's language.
    sub("<html>", '<html lang="en">')  # browsers offer an English -> user language translation

    key_hex = lo.V821_KEY.hex()
    js = (WEBUI_DIR / "leanlink.js").read_text().replace("@@KEY@@", key_hex)
    js = js.replace("@@LATEST@@", f"https://github.com/{repo}/releases/latest")
    js = js.replace("@@ISSUES@@", f"https://github.com/{repo}/issues/new")
    import json as _json
    tr = {f.stem: _json.loads(f.read_text(encoding="utf-8")) for f in sorted((WEBUI_DIR / "i18n").glob("*.json"))}
    assert "en" in tr and all(set(d) == set(tr["en"]) for d in tr.values()), "i18n dictionaries must share the keys of en.json"
    # The ly5140 partition is almost full: leave out comments and indentation, and store the dictionary keys only once.
    import re as _re
    js = _re.sub(r"(?ms)^[ \t]*/\*.*?\*/[ \t]*\n", "", js)
    js = _re.sub(r"(?m)^[ \t]*//.*\n", "", js)
    js = _re.sub(r"(?m)^[ \t]+", "", js)
    keys = list(tr["en"])
    dump = lambda v: _json.dumps(v, ensure_ascii=False, separators=(",", ":"))
    js = js.replace("@@I18N@@", "(function(k,v){var r={};for(var l in v){r[l]={};for(var i=0;i<k.length;i++)r[l][k[i]]=v[l][i];}return r;})("
                    + dump(keys) + "," + dump({lang: [d[k] for k in keys] for lang, d in tr.items()}) + ")")
    assert "@@" not in js
    vendor_js = strip_vendor_cloud(cpbox_js.decode("utf-8"))
    assert not _re.search(r"[\u4e00-\u9fff]", html), "Chinese text left in index.html"
    return html.encode("utf-8"), vendor_js.rstrip("\n").encode("utf-8") + b"\n\n" + js.encode("utf-8")


def check_requirements() -> None:
    missing = [tool for tool in ("unsquashfs", "mksquashfs") if shutil.which(tool) is None]
    if missing:
        raise SystemExit("Missing requirements: " + ", ".join(missing) + " (see docs/BUILDING.md)")


def build_for_profile(profile: ModelProfile, stock_img: Path, out_img: Path, repo: str = DEFAULT_REPO,
                      debug: bool = False) -> None:
    out_img.parent.mkdir(parents=True, exist_ok=True)
    print(f"=== Building {profile.ly_project} ({profile.radio_desc}) from {stock_img}{' [DEBUG]' if debug else ''} ===")

    swu = lo.unwrap_envelope(lo.decrypt(stock_img.read_bytes()))
    archive = lo.CpioArchive.parse(swu)  # also proves a byte-identical re-pack of the stock archive
    lo.validate_sw_description(archive.member("sw-description"), profile.ly_project)

    orig_customer = archive.member("customer")
    orig_info = lo.squashfs_info(orig_customer)

    with tempfile.TemporaryDirectory(prefix=f"leanlink-{profile.model_id}-") as tmp:
        ws = Path(tmp)
        orig_sqfs = ws / "orig.sqfs"
        new_sqfs = ws / "new.sqfs"
        root = ws / "root"
        orig_sqfs.write_bytes(orig_customer)

        subprocess.run(
            ["unsquashfs", "-no-xattrs", "-ignore-errors", "-no-exit-code", "-d", str(root), str(orig_sqfs)],
            check=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )

        replacements = {
            root / "app" / "lyLink.sh": (render_ly_link_sh(profile, debug), 0o755),
            root / "app" / "blink.sh": (PATCHED_BLINK_SH, 0o755),
            root / "app" / "lyLoadModule.sh": (PATCHED_LY_LOAD_MODULE_SH, 0o755),
            root / "app" / "otto_goc": (PATCHED_OTTO_STUB, 0o755),
            root / "app" / "system.json": (render_system_json(profile, debug), 0o755),
        }
        web = root / "ota" / "www"
        new_html, new_js = patch_webui((web / "index.html").read_bytes(), (web / "js" / "cpbox.js").read_bytes(), repo)
        replacements[web / "index.html"] = (new_html, (web / "index.html").stat().st_mode & 0o777)
        replacements[web / "js" / "cpbox.js"] = (new_js, (web / "js" / "cpbox.js").stat().st_mode & 0o777)
        # The vendor translation files stay as they are, except Russian, Chinese and Arabic, which get the English texts
        # (owner's decision; the files must stay because the SquashFS inode count is fixed). LeanLink's own texts come in
        # several languages from leanlink.js. The unused date-picker suffixes go from the WeUI library.
        for gone in ("ru-RU.json", "zh-CN.json", "zh-TW.json", "ar-SA.json"):  # no Russian, Chinese, Arabic (owner)
            lan = web / "lan" / gone
            replacements[lan] = ((web / "lan" / "en-US.json").read_bytes(), lan.stat().st_mode & 0o777)
        weui = (web / "js" / "weui.min.js").read_text(encoding="utf-8")
        for cjk in ("年", "月", "日"):
            weui = weui.replace(cjk, "")
        replacements[web / "js" / "weui.min.js"] = (weui.encode("utf-8"), (web / "js" / "weui.min.js").stat().st_mode & 0o777)
        import re as _re
        for path, (data, _mode) in replacements.items():
            if web in path.parents and path.suffix in (".html", ".css", ".json") or path.name == "weui.min.js":
                left = _re.findall(r"[\u4e00-\u9fff]", data.decode("utf-8", "ignore"))
                assert not left, f"Chinese text left in {path.name}: {left[:5]}"
        if profile.cert_relpath:
            cert_img = BASE / profile.cert_relpath
            cert_arc = lo.CpioArchive.parse(lo.unwrap_envelope(lo.decrypt(cert_img.read_bytes())))
            lo.validate_sw_description(cert_arc.member("sw-description"), profile.ly_project)
            cert_sqfs = ws / "cert.sqfs"
            cert_sqfs.write_bytes(cert_arc.member("customer"))
            crt = subprocess.run(["unsquashfs", "-cat", str(cert_sqfs), "app/raa.crt"], capture_output=True, check=True).stdout
            target = root / "app" / "raa.crt"
            assert target.is_file() and len(crt) > 16 and crt[:16].isdigit() and crt[:8] >= target.read_bytes()[:8], "unexpected raa.crt in " + str(cert_img)
            replacements[target] = (crt, target.stat().st_mode & 0o777)
            print(f"Android Auto certificate from {cert_img.name}: valid-until field {crt[:8].decode('ascii', 'replace')}")
        for png in sorted(SPLASH_DIR.glob("*.png")):
            target = root / "app" / "logo" / png.name
            if target.is_file():
                replacements[target] = (png.read_bytes(), target.stat().st_mode & 0o777)

        # Clean start screen (issue #1): blank copies made from this image's own vendor files
        blank = root / "app" / "ll_blank"
        blank.mkdir()
        (blank / "my.ttf").write_bytes(blank_ttf((root / "app" / "my.ttf").read_bytes()))
        (blank / "my_cp.ttf").write_bytes(blank_ttf((root / "app" / "my.ttf").read_bytes(), keep_widths=True))
        for name in ("bticon.png", "back_48.png"):
            w, h = png_size((root / "app" / "logo" / name).read_bytes())
            (blank / name).write_bytes(transparent_png(w, h))
        for f in blank.iterdir():
            os.chmod(f, 0o644)
        # JPEG decoder for the custom start screen (prebuilt RISC-V binary, rebuild with tools/jpeg2bmp/build.sh)
        jpg_bin = (JPG2BMP_DIR / "ll_jpg2bmp").read_bytes()
        want = (JPG2BMP_DIR / "ll_jpg2bmp.sha256").read_text().split()[0]
        assert hashlib.sha256(jpg_bin).hexdigest() == want, "tools/jpeg2bmp/ll_jpg2bmp does not match ll_jpg2bmp.sha256"
        assert jpg_bin[:4] == b"\x7fELF" and jpg_bin[18:20] == b"\xf3\x00", "ll_jpg2bmp is not a RISC-V ELF"
        assert not (root / "app" / "ll_jpg2bmp").exists()
        (root / "app" / "ll_jpg2bmp").write_bytes(jpg_bin)
        os.chmod(root / "app" / "ll_jpg2bmp", 0o755)
        # Room for the decoder: these vendor pictures are not used in LeanLink (the BT04 remote and the Ottopilot app
        # are disabled, docs/HOW-IT-WORKS.md), so they become fully transparent PNGs of the same size. The files stay
        # (the inode count must stay predictable).
        for name in UNUSED_PICTURES:
            pic = root / "app" / "logo" / name
            if pic.is_file() and not pic.is_symlink():
                w, h = png_size(pic.read_bytes())
                st = pic.stat()
                pic.write_bytes(transparent_png(w, h))
                os.utime(pic, ns=(st.st_atime_ns, st.st_mtime_ns))
        os.chmod(blank, (root / "app" / "logo").stat().st_mode & 0o777)
        added_inodes = 1 + len(list(blank.iterdir())) + 1 + 1  # ll_blank/ and its files, ll.cgi, ll_jpg2bmp
        cgi = web / "cgi-bin" / "ll.cgi"
        cgi.write_bytes(LL_CGI)
        os.chmod(cgi, 0o755)

        for target, (data, mode) in replacements.items():
            assert target.is_file() and not target.is_symlink(), f"Missing target {target}"
            st = target.stat()
            target.write_bytes(data)
            os.chmod(target, mode)
            os.utime(target, ns=(st.st_atime_ns, st.st_mtime_ns))

        console_time = int((root / "dev").stat().st_mtime)
        subprocess.run(
            [
                "mksquashfs",
                str(root),
                str(new_sqfs),
                "-noappend",
                "-comp",
                "xz",
                "-b",
                str(orig_info.block_size),
                "-all-root",
                "-no-tailends",
                "-exports",
                "-no-xattrs",
                "-mkfs-time",
                str(orig_info.mkfs_time),
                "-processors",
                "1",
                "-no-progress",
                "-p",
                f"dev/console C {console_time} 600 0 0 5 1",
            ],
            check=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )

        new_customer = new_sqfs.read_bytes()
        new_info = lo.squashfs_info(new_customer)
        # Only the files LeanLink adds (ll_blank/ with its 4 files, ll.cgi, ll_jpg2bmp) may change the inode count.
        assert new_info.inodes == orig_info.inodes + added_inodes, \
            f"Inode count changed: {new_info.inodes} != {orig_info.inodes} + {added_inodes}"
        assert len(new_customer) <= CUSTOMER_SIZE_LIMIT, f"Customer too big: {len(new_customer)} > {CUSTOMER_SIZE_LIMIT}"

        print(f"Original customer SquashFS: {len(orig_customer):,} bytes (inodes={orig_info.inodes})")
        print(f"Patched  customer SquashFS: {len(new_customer):,} bytes (inodes={new_info.inodes})")

    archive.replace("customer", new_customer)
    new_swu = archive.pack()
    reparsed = lo.CpioArchive.parse(new_swu)
    lo.validate_sw_description(reparsed.member("sw-description"), profile.ly_project)

    out_img.write_bytes(lo.encrypt(lo.wrap_envelope(new_swu)))

    # Full round trip of the written file
    verify = lo.CpioArchive.parse(lo.unwrap_envelope(lo.decrypt(out_img.read_bytes())))
    assert verify.member("customer") == new_customer
    assert verify.member("kernel") == archive.member("kernel")
    print(f"SUCCESS: wrote and verified {out_img} ({out_img.stat().st_size:,} bytes, appver={profile.patched_appver}{'-debug' if debug else ''})")
    if debug:
        print("WARNING: debug image. Anyone on the box Wi-Fi (public password) gets a root shell on port 8080.\n"
              "         Use it only on your own box and flash the normal image afterwards (docs/BUILDING.md).")


def main() -> None:
    parser = argparse.ArgumentParser(description="Build the LeanLink firmware from a stock vendor OTA.")
    parser.add_argument("--model", choices=["6071", "5140", "all"], default="all",
                        help="project ID of the adapter: 6071, 5140 or all (default: all)")
    parser.add_argument("--stock", type=Path,
                        help="stock OTA to patch (only with a single --model; default: stock/<vendor file name>)")
    parser.add_argument("--out", type=Path,
                        help="output image (only with a single --model; default: build/<image name>)")
    parser.add_argument("--debug", action="store_true",
                        help="research only: add a root shell over HTTP on port 8080 (no password) and telnetd on "
                             "2323 if available; appver ends with .LL-debug, output *_debug.img (docs/BUILDING.md)")
    parser.add_argument("--repo", default=DEFAULT_REPO,
                        help=f"GitHub owner/repo for the release link and problem reports (default {DEFAULT_REPO})")
    args = parser.parse_args()

    targets = ["6071", "5140"] if args.model == "all" else [args.model]
    if len(targets) > 1 and (args.stock or args.out):
        parser.error("--stock and --out need a single --model")
    check_requirements()

    built = 0
    for model_id in targets:
        profile = PROFILES[model_id]
        stock = args.stock or BASE / profile.stock_relpath
        out = args.out or BASE / profile.out_relpath
        if args.debug and not args.out:
            out = out.with_name(out.stem + "_debug.img")
        if not stock.is_file():
            if args.model != "all":
                raise SystemExit(f"Missing stock OTA image: {stock} (see docs/BUILDING.md)")
            print(f"SKIP {profile.ly_project}: {stock} not present")
            continue
        build_for_profile(profile, stock, out, args.repo, args.debug)
        built += 1
    if not built:
        raise SystemExit("Nothing built: put the stock OTA images into stock/ (see docs/BUILDING.md)")


if __name__ == "__main__":
    main()
