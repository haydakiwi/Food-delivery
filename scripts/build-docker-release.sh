#!/usr/bin/env bash
# Builds both images for linux/amd64 and saves them as the two submission files:
#   dist/backend-m3.tar   dist/frontend-m3.tar
#
# Run from the repository root:  bash scripts/build-docker-release.sh
set -euo pipefail

cd "$(dirname "$0")/.."

echo "Building images (linux/amd64)..."
docker compose build

mkdir -p dist
echo "Saving dist/backend-m3.tar..."
docker save food-delivery-backend:m3 -o dist/backend-m3.tar
echo "Saving dist/frontend-m3.tar..."
docker save food-delivery-frontend:m3 -o dist/frontend-m3.tar

ls -lh dist/backend-m3.tar dist/frontend-m3.tar
echo "Done. Next: bash scripts/verify-docker-release.sh"