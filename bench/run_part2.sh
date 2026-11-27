#!/usr/bin/env bash
# Partie 2 : UNE version à la fois.  Usage : ./bench/run_part2.sh N   (N = 1, 2 ou 4)
set -euo pipefail
N=${1:?N}
URL=$(gcloud app versions describe fixed$N --service default --format='value(versionUrl)')
mkdir -p raw
# Échauffement : laisse toutes les instances démarrer
TINY_PREFIX=base TINY_USERS=1000 TINY_LOG=raw/warmup_n$N.csv \
  locust -f bench/locustfile.py --headless -u $((8*N)) -r $((8*N)) -t 20s --only-summary --host "$URL"
for C in 1 2 4 8 16 32 64; do
  TINY_PREFIX=base TINY_USERS=1000 TINY_LOG=raw/p2_n${N}_c${C}.csv \
    locust -f bench/locustfile.py --headless -u $C -r $C -t 60s --only-summary --host "$URL"
  sleep 5
done
