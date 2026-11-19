#!/bin/sh
# Creates infra/test-server/.env with fresh random secrets, once. Run on the
# server from this folder:  sh setup.sh <public-ip> <port>
# The file is readable by its owner only and is never committed.
set -eu

ip="${1:?usage: sh setup.sh <public-ip> <port>}"
port="${2:?usage: sh setup.sh <public-ip> <port>}"
cd "$(dirname "$0")"

if [ -f .env ]; then
  echo ".env already exists; keeping its secrets."
  exit 0
fi

rand() { head -c 32 /dev/urandom | base64 | tr -d '/+=\n' | cut -c1-32; }
mail_password="$(rand)"
mail_hash="$(docker run --rm caddy:2.10 caddy hash-password --plaintext "$mail_password")"

umask 077
cat > .env <<EOF
PUBLIC_IP=$ip
PUBLIC_PORT=$port
POSTGRES_PASSWORD=$(rand)
OWNER_PASSWORD=$(rand)
APP_PASSWORD=$(rand)
CONTACT_KEY=$(head -c 32 /dev/urandom | base64 | tr -d '\n')
SEED_PASSWORD=$(rand)
MAIL_USER=rise20
MAIL_PASSWORD=$mail_password
MAIL_HASH='$mail_hash'
EOF
echo "Wrote .env with new secrets."
