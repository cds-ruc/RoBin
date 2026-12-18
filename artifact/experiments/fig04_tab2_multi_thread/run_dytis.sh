#!/usr/bin/env bash
# Supplement an existing Fig. 4 run without changing its original measurements.
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/../../lib/common.sh"
cd "$ROOT"
datasets=("$@")
if [ "$#" -eq 0 ]; then datasets=(linear covid fb-1 osm); fi
for dataset in "${datasets[@]}"; do
  case "$dataset" in
    linear|covid|fb-1|osm) ;;
    *) echo "usage: bash $0 [linear covid fb-1 osm]" >&2; exit 2 ;;
  esac
done
ensure_release_build
prepare_cases
base="$RESULTS"
export ROBIN_RESULTS="$base/dytis"
python3 artifact/lib/run_cases.py --tier extended --experiments fig04_tab2_multi_thread \
  --indexes dytis --datasets "${datasets[@]}"
python3 artifact/lib/combine_fig04.py "$base" "${datasets[@]}"
figures="$(mktemp -d "$base/dytis/combined/figures.XXXXXXXX")"
chmod 755 "$figures"
ROBIN_RESULTS="$base/dytis/combined" python3 artifact/plot/plot.py --mode results \
  --experiments fig04_tab2_multi_thread --output "$figures"
test -s "$figures/multi_thread_overall_thp.pdf"
