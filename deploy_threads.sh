#!/usr/bin/env bash
# Partie 3 : comme deploy_fixed.sh mais gunicorn avec 8 threads. Version "threadsN".
# Usage : ./deploy_threads.sh N
set -euo pipefail
N="${1:?usage: ./deploy_threads.sh N}"
shift
cd "$(dirname "$0")"
YAML="app-threads-${N}.yaml"
trap 'rm -f "$YAML"' EXIT
cat > "$YAML" <<YAMLEOF
runtime: python312
entrypoint: gunicorn -b :\$PORT --workers 1 --threads 8 main:app
instance_class: B1
manual_scaling:
  instances: ${N}
handlers:
- url: /
  script: auto
env_variables:
  SEED_TOKEN: "change-me-seed-token"
YAMLEOF
gcloud app deploy "$YAML" --version "threads${N}" --no-promote --quiet "$@"
