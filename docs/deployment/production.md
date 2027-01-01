# Zarva production deployment

This guide prepares a production deployment on a Linux VPS. Do not use Django's development server in production.

## Architecture

- Nginx terminates HTTPS and serves the built React application.
- Nginx proxies `/api/` and `/admin/` to Gunicorn.
- Gunicorn runs Django's WSGI application on a loopback-only port.
- PostgreSQL stores application data and must not be exposed publicly.

## Required environment

Create `backend/.env` on the server. Never commit this file.

```env
DJANGO_SECRET_KEY=<generate-a-long-random-secret>
DJANGO_DEBUG=False
DJANGO_ALLOWED_HOSTS=zarvaa.ir,www.zarvaa.ir
DJANGO_SECURE_SSL_REDIRECT=True
AUTH_COOKIE_SECURE=True
AUTH_COOKIE_SAMESITE=Lax
DJANGO_TIME_ZONE=Asia/Tehran

DB_NAME=zarva_db
DB_USER=zarva_user
DB_PASSWORD=<unique-strong-database-password>
DB_HOST=127.0.0.1
DB_PORT=5432

CORS_ALLOWED_ORIGINS=https://zarvaa.ir,https://www.zarvaa.ir
CSRF_TRUSTED_ORIGINS=https://zarvaa.ir,https://www.zarvaa.ir
```

Use the actual frontend origins and hostnames. Production does not trust localhost origins by default: set `CORS_ALLOWED_ORIGINS` and `CSRF_TRUSTED_ORIGINS` explicitly when the frontend is cross-origin; for a same-origin deployment, they may remain unset. If the frontend and API are deployed on different sites, configure `AUTH_COOKIE_SAMESITE=None`, `AUTH_COOKIE_SECURE=True`, and the appropriate shared cookie domain only after confirming the domain topology. Do not use wildcard CORS origins with credentials.

Generate a secret key, for example:

```bash
python -c "import secrets; print(secrets.token_urlsafe(64))"
```

## Backend

Install Python 3.12+, create a virtual environment, install dependencies, and configure the environment:

```bash
cd backend
python3.12 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
python manage.py check --deploy
python manage.py migrate
python manage.py createcachetable
python manage.py collectstatic --noinput
```

The database-backed Django cache is shared by all Gunicorn workers and backs login/IP throttling. Keep the cache table in the same protected PostgreSQL database; do not use per-process local-memory caching in production.

Run Gunicorn bound to localhost:

```bash
gunicorn config.wsgi:application --bind 127.0.0.1:8000 --workers 3 --timeout 60
```

Run Gunicorn under a dedicated unprivileged service account and a systemd service in production. Keep the environment file readable only by that account and administrators.

## Frontend

Set the production API URL before building:

```env
VITE_API_URL=https://zarvaa.ir/api/v1
```

Then build:

```bash
cd frontend
npm ci
npm run build
```

Configure Nginx to serve `frontend/dist` and fall back to `index.html` for React routes.

## Nginx routing requirements

Configure HTTPS and redirect HTTP to HTTPS. The HTTPS virtual host should:

- Serve the frontend build directory.
- Proxy `/api/` to `http://127.0.0.1:8000`.
- Proxy `/admin/` to Gunicorn as well.
- Serve Django static files from `backend/staticfiles/` at `/static/`.
- Do not expose the uploaded-media directory as a public Nginx location. Payment receipt images are retrieved through an authenticated, shop-scoped API endpoint.
- Forward the original `Host` and `X-Forwarded-Proto` headers.
- **Overwrite** `X-Forwarded-For` with Nginx's verified client address (`proxy_set_header X-Forwarded-For $remote_addr;`). Do not append an untrusted client-supplied value with `$proxy_add_x_forwarded_for`. Django REST Framework is configured with `NUM_PROXIES=1` and therefore trusts the final address in this header; this is safe only when Gunicorn is loopback-bound and Nginx overwrites the header. If a CDN/load balancer sits in front of Nginx, configure its trusted source ranges and real-IP handling before enabling this setting.
- Set `DJANGO_ADMIN_ALLOWED_IPS` to comma-separated administrator VPN IPs/CIDRs (for example `203.0.113.10/32,10.20.0.0/16`). The Django middleware denies `/admin/` by default in production when no allowlist is configured, and checks the client IP supplied by the trusted Nginx proxy. Also apply the same allowlist at the firewall/Nginx layer. Django superuser checks remain required.
- Set a reasonable request body limit and timeouts.
- Never expose PostgreSQL or Gunicorn directly to the public internet.

Only enable HSTS after HTTPS is working correctly for every relevant hostname. The Django production settings currently enable HSTS with subdomains and preload by default; verify that all subdomains are HTTPS-ready before deployment.

## PostgreSQL backup and restore drill

Use PostgreSQL's custom archive format. Run these commands as an administrator or a restricted backup account; do not put database passwords in shell history or committed scripts. Prefer a protected `~/.pgpass` file (mode `0600`) or the server's secret manager.

Create a timestamped backup:

```bash
install -d -m 0700 /var/backups/zarva
umask 077
pg_dump -Fc -h 127.0.0.1 -U zarva_user -d zarva_db \
  -f "/var/backups/zarva/zarva-$(date +%Y%m%d-%H%M%S).dump"
```

Check that the archive can be read:

```bash
pg_restore --list /var/backups/zarva/zarva-YYYYMMDD-HHMMSS.dump
```

A successful listing is only an archive-integrity check; it is not a restore test. Perform a restore drill into a separate, empty test database. Never test restore by overwriting the live database:

```bash
createdb -h 127.0.0.1 -U postgres -O zarva_user zarva_restore_test
pg_restore --no-owner --role=zarva_user -h 127.0.0.1 \
  -U postgres -d zarva_restore_test \
  /var/backups/zarva/zarva-YYYYMMDD-HHMMSS.dump
```

Then verify the restored database with Django's checks and application-level smoke tests using a staging configuration that points only to `zarva_restore_test`:

```bash
python manage.py check
python manage.py showmigrations --plan
```

Confirm expected shops, users, invoices, payments, inventory movements, and daily closings are present before considering the drill successful. Drop the test database only after verification:

```bash
dropdb -h 127.0.0.1 -U postgres zarva_restore_test
```

Keep backups encrypted at rest, restrict access, copy them off the VPS, and define a retention policy. If user-uploaded media is enabled, back up and restore the `backend/media/` directory separately; a PostgreSQL dump does not contain uploaded files. Keep this directory private: payment receipt images must remain accessible only through the authenticated, shop-scoped receipt endpoint. Record the backup timestamp, archive size, restore duration, and verification outcome. Repeat restore drills periodically.

## First deployment checklist

- [ ] DNS for the domain points to the VPS.
- [ ] Firewall allows only SSH, HTTP, and HTTPS; PostgreSQL is private.
- [ ] PostgreSQL database and restricted application user are created.
- [ ] Production environment variables are configured and protected.
- [ ] `python manage.py check --deploy` has been reviewed.
- [ ] Migrations and static collection completed.
- [ ] Gunicorn runs as an unprivileged service.
- [ ] Nginx serves the frontend and proxies API/admin.
- [ ] HTTPS certificate is installed and renewal is automated.
- [ ] Login, CSRF-protected writes, refresh, logout, and admin are tested over HTTPS.
- [ ] A database backup is created and restore has been tested.
- [ ] Monitoring, log rotation, and security updates are configured.

Do not activate real customer data until backups and restore have been verified. Do not run `DEBUG=True` or disable secure cookies in production.
