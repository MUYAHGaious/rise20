#!/usr/bin/env bash
# Publish RISE 20 to the VPS.
#
#   bash deploy/deploy.sh
#
# Run from Git Bash on the development machine. Uses the SSH login named in
# deploy/site.env. The server pulls the latest code from GitHub, rebuilds the
# Docker containers, and restarts. The database is never touched by a deploy.
# First-time setup: deploy/README.md.
set -euo pipefail

cd "$(dirname "$0")/.."
# shellcheck disable=SC1091
source deploy/site.env

case "$DOMAIN" in
  ""|CHANGE_ME*) echo "Set DOMAIN in deploy/site.env first."; exit 1 ;;
esac
BASE="/home/angwe/rise20"
SITE="https://$DOMAIN"

echo "==> Pulling latest code on the server"
ssh "$SERVER" BASE="$BASE" 'bash -s' <<'REMOTE'
set -euo pipefail
cd "$BASE"
git fetch origin main
BEFORE=$(git rev-parse HEAD)
AFTER=$(git rev-parse origin/main)
if [ "$BEFORE" = "$AFTER" ]; then
  echo "    Already at latest commit ($BEFORE)"
else
  echo "    Updating $BEFORE -> $AFTER"
  git reset --hard origin/main
fi
REMOTE

echo "==> Rebuilding Docker containers"
ssh "$SERVER" BASE="$BASE" 'bash -s' <<'REMOTE'
set -euo pipefail
cd "$BASE"
if [ ! -f infra/production/.env ]; then
  echo "Missing infra/production/.env. Do the one-time setup in deploy/README.md first."; exit 1
fi
docker compose -f infra/production/docker-compose.yml -p rise20 up -d --build
echo "    Containers rebuilt"
REMOTE

echo "==> Checking the live site"
sleep 15
failed=0
for path in / /api/v1/health; do
  code=$(curl -s -o /dev/null -m 20 -w '%{http_code}' "$SITE$path" || true)
  echo "    $code  $SITE$path"
  [ "$code" = "200" ] || failed=1
done
if [ "$failed" = "1" ]; then
  echo "The app is deployed, but a page did not return 200."
  echo "Check: ssh $SERVER 'cd ~/rise20 && docker compose -f infra/production/docker-compose.yml -p rise20 logs --tail 50'"
  echo "If this is the first deploy, finish the one-time setup in deploy/README.md."
  exit 1
fi
echo "Done. $SITE is live."
