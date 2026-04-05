#!/usr/bin/env bash
set -e

mongoimport \
  --uri="mongodb://127.0.0.1:27017" \
  --db osm_db \
  --collection pois \
  --file "test2_osmdata.full.jsonl" \
  --type json \
