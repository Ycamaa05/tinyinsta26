#!/usr/bin/env bash
cd ~/tinyinsta-2026
for N in 1 4; do
  gcloud app versions start fixed$N --quiet
  sleep 90
  ./bench/run_part2.sh $N
  gcloud app versions stop fixed$N --quiet
done
for N in 1 4; do
  gcloud app versions start threads$N --quiet
  sleep 90
  ./bench/run_part3.sh $N
  gcloud app versions stop threads$N --quiet
done
python bench/analyze.py
echo "=== TERMINE ==="
