#!/bin/sh
# Run all tests in one fixed environment (Docker, Alpine), the same on Linux and macOS. The repository is mounted
# read-only. Exit code 0 only if every test passed. Usage: tests/run.sh
set -eu
ROOT=$(cd "$(dirname "$0")/.." && pwd)
IMG=leanlink-tests:3
docker image inspect "$IMG" >/dev/null 2>&1 || docker build -q -t "$IMG" - <<'EOF'
FROM alpine:3.20
RUN apk add --no-cache bash python3 imagemagick imagemagick-jpeg file gcc musl-dev nodejs py3-pygame font-dejavu
EOF
exec docker run --rm -v "$ROOT:/src:ro" -e PYTHONDONTWRITEBYTECODE=1 "$IMG" bash -c '
gcc -O2 -o /tmp/ll_jpg2bmp_native /src/tools/jpeg2bmp/ll_jpg2bmp.c -lm || exit 2
for t in /src/tests/ll_*_test.sh; do
  n=$(basename "$t"); (bash "$t" > "/tmp/$n.log" 2>&1; echo $? > "/tmp/$n.rc") &
done
wait
bad=0
for t in /src/tests/ll_*_test.sh; do
  n=$(basename "$t"); rc=$(cat "/tmp/$n.rc")
  if [ "$rc" = 0 ]; then echo "ok    $n ($(grep -cE "^(PASS|ok) " "/tmp/$n.log") checks)"
  else bad=1; echo "FAIL  $n (exit $rc)"; grep -vE "^(PASS|ok) " "/tmp/$n.log"; fi
done
exit $bad'
