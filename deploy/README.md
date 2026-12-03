# Deploying RISE 20

The site runs as Docker containers (PostgreSQL, API, web) behind the server's
own nginx. The database and secrets in `infra/production/.env` are never touched
by a deploy.

```
/home/angwe/rise20/
  .git/               the code, pulled from GitHub on every deploy
  infra/production/
    .env              secrets (created by setup.sh, mode 600)
    docker-compose.yml
    rise-20.com.nginx
    setup.sh
```

## One-time setup

1. **DNS** — Point `rise-20.com` and `www.rise-20.com` at the server's IP.

2. **Clone the repo** on the server:

   ```bash
   ssh tease
   git clone https://github.com/MUYAHGaious/rise20.git ~/rise20
   ```

3. **Create secrets** on the server:

   ```bash
   ssh tease
   cd ~/rise20/infra/production
   sh setup.sh
   # Then edit .env and fill in the SMTP_/MAIL_ lines (Hostinger mailbox)
   ```

4. **Install nginx config** (as root):

   ```bash
   ssh tease
   sudo cp ~/rise20/infra/production/rise-20.com.nginx /etc/nginx/sites-available/rise-20.com
   sudo ln -sf /etc/nginx/sites-available/rise-20.com /etc/nginx/sites-enabled/
   sudo nginx -t && sudo systemctl reload nginx
   ```

5. **Get SSL** (as root):

   ```bash
   sudo certbot --nginx -d rise-20.com -d www.rise-20.com --redirect
   ```

6. **Create the owner's account**:

   ```bash
   ssh tease
   cd ~/rise20
   docker compose -f infra/production/docker-compose.yml -p rise20 up -d --build
   docker compose -f infra/production/docker-compose.yml -p rise20 exec api python -m app.main create-first-admin
   ```

## Deploying

From the development machine (Git Bash):

```bash
bash deploy/deploy.sh
```

The script pulls the latest code from GitHub, rebuilds the Docker containers,
and checks that the site responds.

## Rollback

If the new version is broken, SSH to the server and revert:

```bash
ssh tease
cd ~/rise20
git log --oneline -10          # find the good commit
git reset --hard <good-commit>
docker compose -f infra/production/docker-compose.yml -p rise20 up -d --build
```
