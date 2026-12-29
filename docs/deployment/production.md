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

Use the actual frontend origins and hostnames. If the frontend and API are deployed on different sites, configure `AUTH_COOKIE_SAMESITE=None`, `AUTH_COOKIE_SECURE=True`, and the appropriate shared cookie domain only after confirming the domain topology. Do not use wildcard CORS origins with credentials.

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
python manage.py collectstatic --noinput
```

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
- Forward the original `Host`, `X-Forwarded-For`, and `X-Forwarded-Proto` headers.
- Set a reasonable request body limit and timeouts.
- Never expose PostgreSQL or Gunicorn directly to the public internet.

Only enable HSTS after HTTPS is working correctly for every relevant hostname. The Django production settings currently enable HSTS with subdomains and preload by default; verify that all subdomains are HTTPS-ready before deployment.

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
