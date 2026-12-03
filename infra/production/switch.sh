#!/usr/bin/env bash
# Moves rise-20.com from the test-server stack to the production stack, copying
# the database. Run on the server, in a terminal that can ask for your sudo
# password:  bash ~/rise20/infra/production/switch.sh
#
#   bash switch.sh --rehearse   copies the data and starts production without
#                               touching nginx or the live site, then stops it.
#
# If a step fails after the live site has been paused, the old setup is put back.
# The test-server database volume is never changed or deleted.
set -euo pipefail
cd "$(dirname "$0")/../.."

REHEARSE=0
[ "${1:-}" = "--rehearse" ] && REHEARSE=1

PROD=(docker compose -f infra/production/docker-compose.yml -p rise20)
TEST=(docker compose -f infra/test-server/docker-compose.yml -p rise20-test)
SITE_CONF=/etc/nginx/sites-available/rise-20.com
BACKUP="$HOME/rise20-backup-$(date +%Y%m%d-%H%M%S)"

if grep -q '127.0.0.1:8322' "$SITE_CONF"; then
  echo "nginx already points at production. Nothing to do."
  exit 0
fi
# Reload through systemd when it runs nginx. If nginx was started by hand,
# signal that master process directly.
nginx_master() { ps -eo pid=,ppid=,args= | awk '$2 == 1 && /nginx: master/ {print $1}'; }
reload_nginx() {
  sudo nginx -t -q || return 1
  if systemctl is-active --quiet nginx; then
    sudo systemctl reload nginx
  else
    local pid
    pid=$(nginx_master)
    [ "$(echo "$pid" | wc -w)" = 1 ] || { echo "Cannot tell which nginx to reload."; return 1; }
    sudo kill -HUP "$pid"
  fi
}

if [ "$REHEARSE" = 0 ]; then
  sudo -v
  systemctl is-active --quiet nginx || [ "$(nginx_master | wc -w)" = 1 ] ||
    { echo "No single running nginx found. Nothing changed."; exit 1; }
fi

umask 077
mkdir -p "$BACKUP"
cp infra/production/.env "$BACKUP/production.env"
cp "$SITE_CONF" "$BACKUP/rise-20.com.nginx"

# Phone numbers are encrypted with this key, so it has to move with the data.
key=$(grep '^CONTACT_KEY=' infra/test-server/.env)
{ grep -v '^CONTACT_KEY=' infra/production/.env; echo "$key"; } > "$BACKUP/new.env"
cat "$BACKUP/new.env" > infra/production/.env
rm "$BACKUP/new.env"

echo "==> Building production"
"${PROD[@]}" build
"${PROD[@]}" up -d --wait postgres

paused=0
nginx_changed=0
undo() {
  status=$?
  trap - EXIT
  set +e # every restore step must run, even if an earlier one fails
  if [ "$status" != 0 ]; then
    echo "!! Failed. Putting the old setup back."
    "${PROD[@]}" stop api web
    [ "$paused" = 0 ] || "${TEST[@]}" start api web
    if [ "$nginx_changed" = 1 ]; then
      sudo cp "$BACKUP/rise-20.com.nginx" "$SITE_CONF"
      reload_nginx || echo "!! nginx was not reloaded. Its config file has been restored."
    fi
  fi
  exit "$status"
}
trap undo EXIT

if [ "$REHEARSE" = 0 ]; then
  echo "==> Pausing the live site"
  paused=1
  "${TEST[@]}" stop web api
fi

echo "==> Copying the database"
"${PROD[@]}" stop api web
"${TEST[@]}" exec -T postgres pg_dump -U postgres -Fc rise20 > "$BACKUP/rise20.dump"
"${PROD[@]}" exec -T postgres psql -U postgres -d postgres -v ON_ERROR_STOP=1 -q \
  -c 'DROP DATABASE IF EXISTS rise20 WITH (FORCE)'
"${PROD[@]}" exec -T postgres pg_restore -U postgres -d postgres --create --exit-on-error < "$BACKUP/rise20.dump"

count='select count(*) from users'
old=$("${TEST[@]}" exec -T postgres psql -U postgres -d rise20 -Atc "$count")
new=$("${PROD[@]}" exec -T postgres psql -U postgres -d rise20 -Atc "$count")
echo "    accounts: $old before, $new after"
[ "$old" = "$new" ]

echo "==> Starting production"
"${PROD[@]}" up -d
curl -fsS --retry 30 --retry-delay 2 --retry-all-errors -o /dev/null http://127.0.0.1:8322/api/v1/health
curl -fsS --retry 30 --retry-delay 2 --retry-all-errors -o /dev/null http://127.0.0.1:8321/

if [ "$REHEARSE" = 1 ]; then
  "${PROD[@]}" stop api web
  echo "Rehearsal passed. The live site was not touched."
  exit 0
fi

echo "==> Pointing nginx at production"
nginx_changed=1
sudo cp infra/production/rise-20.com.nginx "$SITE_CONF"
reload_nginx
for path in / /api/v1/health; do
  curl -fsS --retry 5 --retry-delay 2 --retry-all-errors -o /dev/null \
    --resolve rise-20.com:443:127.0.0.1 "https://rise-20.com$path"
done

trap - EXIT
"${TEST[@]}" stop
echo "Done. https://rise-20.com now runs on production. Backup: $BACKUP"
