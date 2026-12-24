# Sourced by the tests: need TOOL... ends the test with exit code 2 if a tool is missing.
need() {
  local t miss=
  for t in "$@"; do command -v "$t" >/dev/null 2>&1 || miss="$miss $t"; done
  [ -z "$miss" ] || { echo "MISSING TOOLS:$miss (run tests/run.sh, it brings its own)"; exit 2; }
}
