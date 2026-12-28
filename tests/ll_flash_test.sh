#!/usr/bin/env bash
# flash.sh against a fake adapter (curl and sleep are replaced): which updater states may be flashed.
HERE=$(cd "$(dirname "$0")/.." && pwd); W=$(mktemp -d); trap 'rm -rf "$W"' EXIT; FAILS=0
mkdir "$W/bin"; printf '#!/bin/sh\nexit 0\n' > "$W/bin/sleep"
cat > "$W/bin/curl" <<'C'
#!/bin/sh
case "$*" in
  *id=upload*) echo up >> "$FAKE/uploads"; echo '{"code": 0, "msg": "upload successful"}' ;;
  *id=host*) if [ -f "$FAKE/uploads" ]; then n=$(cat "$FAKE/n"); [ "$(wc -l < "$FAKE/after")" -gt "$n" ] && n=$((n+1)); echo "$n" > "$FAKE/n"; set -- $(sed -n "${n}p" "$FAKE/after"); else set -- $(cat "$FAKE/before"); fi
    echo "{\"sys\": {\"appver\" : \"$1\"}, \"update\": $2, \"name\": \"CAR2-TEST\"}" ;;
  *) echo '{"code": 0}' ;;
esac
C
chmod +x "$W/bin/"*; : > "$W/leanlink-6071-test.img"; : > "$W/leanlink-5140-test.img"
t() { # name, image, before, after (; separated), wanted exit code, wanted uploads, wanted text
  export FAKE=$W/f; rm -rf "$FAKE"; mkdir "$FAKE"; echo "$3" > "$FAKE/before"; echo "$4" | tr ';' '\n' > "$FAKE/after"; echo 0 > "$FAKE/n"
  out=$(PATH="$W/bin:$PATH" sh "$HERE/flash.sh" -c 0 "$W/$2" 2>&1); rc=$?; up=$(cat "$FAKE/uploads" 2>/dev/null | wc -l | tr -d ' ')
  if [ "$rc" = "$5" ] && [ "$up" = "$6" ] && printf '%s' "$out" | grep -q "$7"; then echo "PASS $1"; else echo "FAIL $1 (rc=$rc uploads=$up)"; echo "$out"; FAILS=$((FAILS+1)); fi; }
I=leanlink-6071-test.img; R=00000000.6071.2; L=26122231.6071.2.LL
t "normal update" $I "$L 0" "$L 2;$L 2;$L 3;$L 0" 0 1 "Done"
t "rescue system, state 4: flashed" $I "$R 4" "$R 2;$R 3;$L 0" 0 1 "rescue system"
t "rescue system: the old state 4 is still reported at first" $I "$R 4" "$R 4;$R 4;$R 2;$R 3;$L 0" 0 1 "Done"
t "rescue system: the new write fails too" $I "$R 4" "$R 2;$R 4;$R 4;$R 4;$R 4;$R 4" 1 1 "failed with state 4"
t "rescue system, writing (state 2): refused" $I "$R 2" "$R 2" 1 0 "busy"
t "normal system, state 4: refused" $I "$L 4" "$L 4" 1 0 "busy"
t "normal system, state 2: refused" $I "$L 2" "$L 2" 1 0 "busy"
t "normal system: the write fails" $I "$L 0" "$L 2;$L 4" 1 1 "failed with state 4"
t "rescue system: image for the other model refused" leanlink-5140-test.img "$R 4" "$R 4" 1 0 "refusing"
exit $((FAILS > 0))
