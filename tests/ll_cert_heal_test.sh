#!/bin/bash
# Test of the raa.crt heal block of lyLink.sh (built by tools/build_patched_ota.py) under busybox sh, on temp copies.
# Usage: tests/ll_cert_heal_test.sh   (needs busybox, python3)
set -u
# stop early with a clear message instead of dozens of misleading failures
. "$(dirname "$0")/need.sh"
need busybox python3
HERE=$(cd "$(dirname "$0")/.." && pwd)
W=$(mktemp -d); trap 'rm -rf "$W"' EXIT
python3 - "$HERE" "$W" <<'PY'
import sys, re
sys.path.insert(0, sys.argv[1] + "/tools")
import build_patched_ota as b
src = b.render_ly_link_sh(b.PROFILES["6071"]).decode()
m = re.search(r'b=\$\(head -c 1 /mnt/logo/raa\.crt.*?\nfi\n', src, re.S)
assert m, "heal block not found in lyLink.sh"
open(sys.argv[2] + "/heal.frag", "w").write(m.group(0).replace("/mnt/logo/raa.crt", "$CRT"))
PY
FAILS=0
chk() { if [ "$2" = "$3" ]; then echo "ok   $1"; else echo "FAIL $1 (want '$2' got '$3')"; FAILS=$((FAILS+1)); fi; }
run() { CRT=$W/raa.crt busybox sh -c ". $W/heal.frag" 2>&1; }
printf '!0261223REST-OF-CERT\n' > "$W/raa.crt"; out=$(run)
chk "'!' healed, rest unchanged" "20261223REST-OF-CERT" "$(cat "$W/raa.crt")"; chk "no output" "" "$out"
chk "size unchanged" "21" "$(wc -c < "$W/raa.crt")"
printf 'x0261223REST-OF-CERT\n' > "$W/raa.crt"; run >/dev/null
chk "'x' (expired) healed" "20261223REST-OF-CERT" "$(cat "$W/raa.crt")"
printf '20261223REST-OF-CERT\n' > "$W/raa.crt"; run >/dev/null
chk "'2' untouched" "20261223REST-OF-CERT" "$(cat "$W/raa.crt")"
rm -f "$W/raa.crt"; out=$(run); chk "missing file: no error" "" "$out"; chk "missing file: not created" "no" "$([ -e "$W/raa.crt" ] && echo yes || echo no)"
[ $FAILS = 0 ] && echo "all ok" || { echo "$FAILS failed"; exit 1; }
