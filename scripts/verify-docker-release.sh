#!/usr/bin/env bash
# Checks the release the way the TA will run it: an empty folder containing only
# docker-compose.yml and the two .tar files, no source code, no rebuilding.
#
#   bash scripts/verify-docker-release.sh               # full check (loads tars, starts, tests, stops)
#   bash scripts/verify-docker-release.sh --url URL     # only the HTTP checks, against a running app
#
# Uses its own compose project name, so it doesn't touch other running containers.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
PASSWORD="Password123!"
FAILURES=0

pass() { printf '  PASS  %s\n' "$1"; }
fail() { printf '  FAIL  %s\n' "$1"; FAILURES=$((FAILURES + 1)); }

http_status() { curl -s -o /dev/null -w '%{http_code}' "$1"; }

check_status() { # url expected description
  local got
  got="$(http_status "$1")"
  if [ "$got" = "$2" ]; then pass "$3 ($got)"; else fail "$3 (expected $2, got $got)"; fi
}

check_contains() { # url text description
  if curl -s "$1" | grep -q "$2"; then pass "$3"; else fail "$3 (\"$2\" not found)"; fi
}

check_login() { # base email expected_role
  local token me
  token="$(curl -s -X POST "$1/auth/login" -H 'Content-Type: application/json' \
    -d "{\"email\":\"$2\",\"password\":\"$PASSWORD\"}" |
    sed -n 's/.*"access_token" *: *"\([^"]*\)".*/\1/p')"
  if [ -z "$token" ]; then fail "login $2"; return; fi
  me="$(curl -s "$1/customers/me" -H "Authorization: Bearer $token")"
  if echo "$me" | grep -q "\"role\" *: *\"$3\""; then pass "login $2 -> $3"; else fail "login $2 role (got: $me)"; fi
}

run_http_checks() {
  local base="$1"
  echo "HTTP checks against $base"
  check_status "$base/" 302 "root redirects to the frontend"
  check_contains "$base/frontend/" "Crew Eats" "frontend page loads"
  check_status "$base/frontend/app.js" 200 "app.js served"
  check_status "$base/frontend/api.js" 200 "api.js served"
  check_contains "$base/frontend/styles.css" "Crew Eats" "redesign stylesheet served"
  check_status "$base/frontend/fonts/bricolage-grotesque.woff2" 200 "font served"
  check_contains "$base/health" "ok" "backend reachable through the frontend (/health)"
  check_status "$base/docs" 200 "API docs (/docs)"
  check_status "$base/openapi.json" 200 "OpenAPI schema"
  check_contains "$base/restaurants" "Sakura Sushi House" "demo restaurants loaded"
  check_login "$base" "alice@example.com" "customer"
  check_login "$base" "owner@example.com" "restaurant_owner"
  check_login "$base" "dispatch@example.com" "delivery_manager"
  check_login "$base" "admin@example.com" "admin"
}

if [ "${1:-}" = "--url" ]; then
  run_http_checks "${2:?give a URL, e.g. http://localhost:8080}"
else
  for f in "$ROOT/dist/backend-m3.tar" "$ROOT/dist/frontend-m3.tar"; do
    [ -f "$f" ] || { echo "Missing $f. Run scripts/build-docker-release.sh first."; exit 1; }
  done

  WORK="$(mktemp -d)"
  cp "$ROOT/docker-compose.yml" "$ROOT/dist/backend-m3.tar" "$ROOT/dist/frontend-m3.tar" "$WORK/"
  cd "$WORK"
  PROJECT="m3verify"
  cleanup() { docker compose -p "$PROJECT" down >/dev/null 2>&1 || true; }
  trap cleanup EXIT

  echo "Clean folder (like the TA's): $WORK"
  ls -1 "$WORK"
  echo "Loading images from the .tar files..."
  docker load -i backend-m3.tar
  docker load -i frontend-m3.tar

  echo "Starting with 'docker compose up' (no source code in this folder)..."
  docker compose -p "$PROJECT" up -d

  echo "Waiting for the app..."
  for _ in $(seq 1 60); do
    [ "$(http_status http://localhost:8080/health)" = "200" ] && break
    sleep 2
  done

  run_http_checks "http://localhost:8080"
  check_contains "http://localhost:8000/health" "ok" "backend also reachable directly on :8000"
fi

echo
if [ "$FAILURES" -eq 0 ]; then
  echo "ALL CHECKS PASSED"
else
  echo "$FAILURES CHECK(S) FAILED"
  exit 1
fi