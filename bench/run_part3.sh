#!/usr/bin/env bash
# Partie 3 : même protocole que la partie 2, sur la version threadsN.  Usage : ./bench/run_part3.sh N
set -euo pipefail
N=${1:?N}
URL=$(gcloud app versions describe threads$N --service default --format='value(versionUrl)')
mkdir -p raw
TINY_PREFIX=base TINY_USERS=1000 TINY_LOG=raw/warmup3_n$N.csv \
  locust -f bench/locustfile.py --headless -u $((8*N)) -r $((8*N)) -t 20s --only-summary --host "$URL"
for C in 1 2 4 8 16 32 64; do
  TINY_PREFIX=base TINY_USERS=1000 TINY_LOG=raw/p3_n${N}_c${C}.csv \
    locust -f bench/locustfile.py --headless -u $C -r $C -t 60s --only-summary --host "$URL"
  sleep 5
done
