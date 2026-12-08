# Videoflix Backend

Django REST Framework backend for the Videoflix school project.

Entwickelt im Rahmen des Weiterbildungsprogramms der Developer Akademie GmbH.

## Current status

Day 1 provides the Docker infrastructure, PostgreSQL account model, Redis cache,
RQ worker, Django admin and setup tests. The ten account/video API operations
are not implemented yet. Registration, activation, JWT cookies, password reset
and video processing follow in later stages.

## Requirements

- Docker Desktop with Docker Compose.
- Git for obtaining the backend and the separate Academy frontend.
- Python 3 for serving the separate frontend locally.
- Ports 8000 and 5500 available on the host.

The original Academy setup uses Python 3.12 Alpine, PostgreSQL, Redis and Nginx.
Its RQ worker runs inside the backend container. All backend dependencies are
pinned in `requirements.txt`; the supplied Compose file uses `latest` image tags.

## Configure and start

Run the following from the backend repository directory:

```bash
cp .env.example .env
```

Do not overwrite an existing configured `.env`. Replace the placeholder values
for `SECRET_KEY`, `DB_PASSWORD` and `DJANGO_SUPERUSER_PASSWORD` with separate,
random local values. Keep `.env` private. For example, generate one value with:

```bash
python3 -c 'import secrets; print(secrets.token_urlsafe(48))'
```

Keep the provided variable names. Additional variables in `.env.example`
configure CORS, the frontend URL and local email capture.

```bash
docker compose config --quiet
docker compose up --build -d
docker compose ps
docker compose logs --tail=50 backend web
```

The supplied entrypoint collects static files, checks/generates migrations,
applies migrations, creates the local superuser if necessary, starts the RQ
worker and then starts Gunicorn. Nginx exposes the application on port 8000.

- Admin: <http://127.0.0.1:8000/admin/>
- Planned API root: <http://127.0.0.1:8000/api/>
- Frontend origin: <http://127.0.0.1:5500>

Sign in to Django admin with `DJANGO_SUPERUSER_EMAIL` and
`DJANGO_SUPERUSER_PASSWORD` from your local `.env`. The retained username field
keeps the custom account model compatible with the original entrypoint.
Normal accounts default to inactive; superusers are active. Email is normalized
to lowercase and has a case-insensitive database uniqueness constraint.

If port 8000 is occupied, stop the conflicting local service before starting
Videoflix. Do not change the supplied Docker files to work around a port conflict.
If a failed start leaves the web container without its network attachment,
free the port and recreate just that container:

```bash
docker compose up -d --force-recreate web
```

Stop Videoflix without removing database or media volumes:

```bash
docker compose stop
```

## Separate frontend

The Academy frontend is not included in this repository. Obtain it separately,
subject to its own README, learning license and source notices:

```bash
git clone https://github.com/Developer-Akademie-Backendkurs/project.Videoflix.git ../Videoflix_Frontend
git -C ../Videoflix_Frontend checkout eec23e014aabefacb22c02dbf1532aa3857ddd75
python3 -m http.server 5500 --bind 127.0.0.1 --directory ../Videoflix_Frontend
```

Open <http://127.0.0.1:5500>. The frontend already targets
`http://127.0.0.1:8000/api/`. Its account and video flows will remain unavailable
until those API operations are implemented. Keep the frontend outside the
backend repository and preserve its license and attribution.

Frontend revision checked: `eec23e014aabefacb22c02dbf1532aa3857ddd75`.

## Storage and background work

- PostgreSQL contains the application data. No SQLite database is used.
- Redis database 1 is the cache; database 0 contains the default RQ queue.
- The web process and RQ worker share the same backend container filesystem.
- Public thumbnails belong under `media/`, served directly by the supplied Nginx.
- Video originals and HLS outputs belong under `private_media/`, outside the
  public media directory. Protected streaming endpoints will serve them later.
- Both media directories, `.env`, logs and temporary data are excluded from Git.

The default email backend writes messages to `.local/emails/` for local checks.
It does not send SMTP mail. The Django test runner captures mail in memory.
Activation and reset mail flows are not implemented yet. To send real email
later, configure the SMTP values and set
`EMAIL_BACKEND=django.core.mail.backends.smtp.EmailBackend` locally.

## Checks

```bash
docker compose exec -T backend python manage.py check
docker compose exec -T backend python manage.py makemigrations --check --dry-run
docker compose exec -T backend python manage.py migrate --check
docker compose exec -T backend python manage.py test --verbosity 2
docker compose exec -T backend python -m pip check
```

Django creates and removes a separate PostgreSQL test database. It does not
reuse the development database for test records.

Import `postman/videoflix-setup.postman_collection.json` into Postman. It uses
`base_url`, `server_url` and `frontend_url`, with no stored credentials or
exported cookies. The installed Postman CLI can run it locally:

```bash
/Users/crauch/.local/bin/postman collection run postman/videoflix-setup.postman_collection.json --no-report-events --bail
```

The setup collection checks admin access boundaries, CORS and frontend
availability. Its `/api/video/` preflight checks CORS middleware only; it does
not establish a working video API. Account, email and HLS collections follow
their implementations. See [test results](postman/TEST_RESULTS.md) and the
[development diary](DEVELOPMENT_DIARY.md) for completed checks and limitations.

## Academy sources

- [Project checklist and seven user stories](https://docs.google.com/document/d/1kPE-vPrYwHa-YkFBCbtISCnaVDdQK6jh-AgYfFHvXQI/edit)
- [API documentation](https://cdn.developerakademie.com/courses/Backend/EndpointDoku/index.html?name=videoflix)
- [API contract data](https://cdn.developerakademie.com/courses/Backend/EndpointDoku/videoflix.doku.json)
- [Original Docker setup](https://github.com/Developer-Akademie-Backendkurs/material.videoflix-docker-files)

The supplied `backend.Dockerfile`, `backend.entrypoint.sh`, `docker-compose.yml`,
`nginx.conf` and `.dockerignore` are unchanged from Docker starter revision
`d7d4850fad03c9ad09eacb845f4dd2e4acacc9fa`. Existing source notices are retained.
