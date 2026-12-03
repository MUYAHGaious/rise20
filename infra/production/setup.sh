#!/bin/sh
# Creates infra/production/.env with fresh random secrets, once. Run on the
# server from this folder:  sh setup.sh
# The file is readable by its owner only and is never committed. Fill in the
# five SMTP_/MAIL_ lines yourself afterwards (Hostinger mailbox details).
set -eu
cd "$(dirname "$0")"

if [ -f .env ]; then
  echo ".env already exists; keeping its secrets."
  exit 0
fi

rand() { head -c 32 /dev/urandom | base64 | tr -d '/+=\n' | cut -c1-32; }

umask 077
cat > .env <<EOF
POSTGRES_PASSWORD=$(rand)
OWNER_PASSWORD=$(rand)
APP_PASSWORD=$(rand)
CONTACT_KEY=$(head -c 32 /dev/urandom | base64 | tr -d '\n')

# Hostinger mail. Fill these in, e.g. with: nano .env
# Put the password in single quotes, or Docker rewrites any $ inside it.
SMTP_HOST=smtp.hostinger.com
SMTP_PORT=587
SMTP_USERNAME=
SMTP_PASSWORD=
MAIL_FROM=RISE 20 <no-reply@rise-20.com>
EOF
echo "Wrote .env. Now add the Hostinger mailbox username and password to it."
