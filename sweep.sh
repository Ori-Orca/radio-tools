#!/usr/bin/env bash
# Edit the defaults below or set them inline, e.g. SIGMAS="4 5 6" bash sweep.sh
set -euo pipefail
cd "$(dirname "$0")"
IMAGE=${IMAGE:-data/P17-official-20as.fits}
CATALOG=${CATALOG-data/P17-reference.csv}
OUT=${OUT:-results/sweep}
SIGMAS=${SIGMAS:-"4 5 6"}
METHOD=${METHOD:-sep}
MINAREA=${MINAREA:-5}
ISLAND=${ISLAND:-3}
RADIUS=${RADIUS:-15}
CORES=${CORES:-4}
TARGET=${TARGET:-0}
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
case "$METHOD" in
  sep|aegean) py=.venv/bin/python ;;
  pybdsf) py=.bdsf/bin/python ;;
  *) echo "METHOD must be sep, aegean or pybdsf" >&2; exit 2 ;;
esac
[[ -f "$IMAGE" ]] || { echo "Missing image: $IMAGE" >&2; exit 2; }
[[ -z "$CATALOG" || -f "$CATALOG" ]] || { echo "Missing catalog: $CATALOG" >&2; exit 2; }
[[ ! -e "$OUT" ]] || { echo "Choose a new OUT directory: $OUT" >&2; exit 2; }
mkdir -p "$OUT"
printf 'sigma,method,detections,matched\n' > "$OUT/summary.csv"
for sigma in $SIGMAS; do
  [[ "$sigma" =~ ^[0-9]+([.][0-9]+)?$ ]] || { echo 'Invalid SIGMAS' >&2; exit 2; }
  dest="$OUT/sigma-$sigma"
  args=("$IMAGE" --out "$dest" --target "$TARGET" --sigma "$sigma"
        --island "$ISLAND" --minarea "$MINAREA" --cores "$CORES" --radius "$RADIUS")
  if [[ -n "$CATALOG" ]]; then args+=(--catalog "$CATALOG"); fi
  printf '%q ' "$py" "radio_$METHOD.py" "${args[@]}" > "$OUT/sigma-$sigma.command"
  printf '\n' >> "$OUT/sigma-$sigma.command"
  "$py" "radio_$METHOD.py" "${args[@]}" 2>&1 | tee "$OUT/sigma-$sigma.log"
  "$py" - "$dest" "$sigma" "$METHOD" <<'PY' >> "$OUT/summary.csv"
import csv, sys
from pathlib import Path
d, threshold, method = sys.argv[1:]
with (Path(d)/(method+'.csv')).open() as f:
    n = sum(1 for _ in csv.DictReader(f))
matched = ''
if (Path(d)/'nearest.csv').exists():
    with (Path(d)/'nearest.csv').open() as f:
        matched = sum(row['matched']=='True' for row in csv.DictReader(f))
print(threshold, method, n, matched, sep=',')
PY
done
cat "$OUT/summary.csv"
