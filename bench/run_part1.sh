#!/usr/bin/env bash
# Partie 1 : fixed1, 1 requête à la fois (-u 1). Lancer dans tmux.
set -euo pipefail
URL=$(gcloud app versions describe fixed1 --service default --format='value(versionUrl)')
echo "URL=$URL"
mkdir -p raw
run() { # prefix users
  TINY_PREFIX=$1 TINY_USERS=$2 TINY_LOG=raw/p1_$1.csv \
    locust -f bench/locustfile.py --headless -u 1 -r 1 -t 60s --only-summary --host "$URL"
}
# Échauffement (démarrage à froid exclu des mesures)
TINY_PREFIX=base TINY_USERS=1000 TINY_LOG=raw/warmup.csv \
  locust -f bench/locustfile.py --headless -u 1 -r 1 -t 15s --only-summary --host "$URL"
run base 1000; run u100 100; run u10000 10000
run p10 100;  run p100 100; run p1000 100
# Facteur F : jeux f05..f100 (120 utilisateurs). Attention : coûteux à F élevé.
for f in $(seq 5 5 100); do run "$(printf 'f%02d' $f)" 120; done
