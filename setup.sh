#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
root=$PWD
py=${PYTHON:-python3.10}
"$py" -c 'import sys; assert sys.version_info[:2]==(3,10), "Use CPython 3.10"'
case "$(uname -sm)" in
  "Linux x86_64"|"Linux aarch64") ;;
  *) echo 'Use Linux x86_64 or aarch64, e.g. Ubuntu 22.04.' >&2; exit 2;;
esac
for env in .venv .bdsf; do
  if [[ -e $env && ! -e $env/.radio-tools-env ]]; then
    echo "$env exists. Use a clean checkout to protect the existing environment." >&2
    exit 2
  fi
done
for env in .venv .bdsf; do
  if [[ ! -d $env ]]; then
    "$py" -m venv "$env"
    touch "$env/.radio-tools-env"
  fi
  lock=requirements-main.lock
  if [[ $env == .bdsf ]]; then lock=requirements-bdsf.lock; fi
  "$env/bin/python" -m pip install --only-binary=:all: -r "$lock"
  "$env/bin/python" -m pip check
done
if [[ $(uname -m) == aarch64 ]]; then
  bash build_arm.sh
fi
.venv/bin/python -c 'import sep; from AegeanTools.source_finder import SourceFinder; print("SEP and Aegean ready")'
.bdsf/bin/python -c 'import bdsf; print("PyBDSF", bdsf.__version__)'
