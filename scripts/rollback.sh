#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."

git checkout HEAD~1
docker compose up --build -d
docker compose ps
