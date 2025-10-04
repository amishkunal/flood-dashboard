#!/usr/bin/env bash
set -euo pipefail
REGION=${1:?"Usage: $0 <region>"}
BBOX=$(python - <<'PY'
import yaml,sys
with open('data_pipeline/regions.yaml') as f:
    y=yaml.safe_load(f)
print(','.join(map(str,y[sys.argv[1]])))
PY
$REGION)
python data_pipeline/osm_flood_zones.py --region "$REGION" --bbox "$BBOX"
python data_pipeline/forecast_xgb.py --region "$REGION"
echo "Done. Hit: /facilities?region=$REGION and /risk-summary?region=$REGION"




