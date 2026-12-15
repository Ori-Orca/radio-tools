#!/usr/bin/env bash
# Usage: bash run_all.sh INPUT OUTPUT [--catalog FILE] [--target 20 ...]
set -eu
if [ "$#" -lt 2 ]; then echo 'Usage: bash run_all.sh INPUT OUTPUT [options]' >&2; exit 2; fi
input="$1"
out="$2"
shift 2
here="$(cd "$(dirname "$0")" && pwd)"
py="${PYTHON:-python}"
if [ -x "$here/.venv/bin/python" ]; then py="$here/.venv/bin/python"; fi
bd="$py"
if [ -x "$here/.bdsf/bin/python" ]; then bd="$here/.bdsf/bin/python"; fi
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
"$py" "$here/radio_sep.py" "$input" --out "$out/sep" "$@"
"$py" "$here/radio_aegean.py" "$input" --out "$out/aegean" "$@"
"$bd" "$here/radio_pybdsf.py" "$input" --out "$out/pybdsf" "$@"

