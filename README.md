# Videoflix Backend

Django REST Framework backend for the Videoflix school project.

Entwickelt im Rahmen des Weiterbildungsprogramms der Developer Akademie GmbH.

## Current status

The Docker stack supports account flows, admin video uploads and the protected
video catalog. The RQ worker generates thumbnails and three HLS renditions.
All ten API operations are verified locally, including protected HLS playback.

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
`http://127.0.0.1:8000/api/`. Sign in with an active account to view the video
catalog. Keep the frontend separate and preserve its license and attribution.

Frontend revision checked: `eec23e014aabefacb22c02dbf1532aa3857ddd75`.

## Storage and background work

- PostgreSQL contains the application data. No SQLite database is used.
- Redis database 1 is the cache; database 0 contains the default RQ queue.
- The web process and RQ worker share the same backend container filesystem.
- Public thumbnails belong under `media/`, served directly by the supplied Nginx.
- Video originals and HLS outputs belong under `private_media/`, outside the
  public media directory. The API serves HLS to signed-in viewers.
- Both media directories, `.env`, logs and temporary data are excluded from Git.

The default email backend writes messages to `.local/emails/` for local checks.
It does not send SMTP mail. The Django test runner captures mail in memory.
Registration creates an inactive account and queues activation mail after the
database commit. The real RQ worker sends text and HTML alternatives. The link
opens `pages/auth/activate.html?uid=...&token=...` in the separate frontend.
Copy the entire link from the text part of the local mail and open it in a
browser. Successful activation returns 200; invalid, expired or reused links
return 400. `PASSWORD_RESET_TIMEOUT` sets link lifetime in seconds (default
86400). The activation token uses a distinct signing salt from password reset.

Registration returns exactly `user.id`, `user.email` and `token`, as required
by the API documentation. This token is an activation token, not a login JWT.
Because it is returned to the registering client, activation alone does not
prove access to an email inbox. Actual mail receipt must be checked separately.

Registration input errors return the same general message with 400; foreign
browser origins receive 403. No JWT cookies are issued by these endpoints.
The worker retries failed mail jobs twice. Queue submission failures are logged
after commit: a 201 confirms account creation, not successful delivery. Inspect
`docker compose logs backend` for errors. Failed jobs can be retried after
fixing the mail configuration; if submission failed before a job existed,
an administrator can queue a new message in `python manage.py shell`:

```python
from django.contrib.auth import get_user_model
from auth_app.services import queue_activation_email
from auth_app.tokens import activation_token

user = get_user_model().objects.get(email="your-local-test-address@example.com")
queue_activation_email(user.pk, activation_token.make_token(user))
```

To send SMTP mail later, configure the SMTP values and set
`EMAIL_BACKEND=django.core.mail.backends.smtp.EmailBackend` locally.
Apply environment changes with `docker compose up -d --force-recreate backend`.
An SMTP acceptance result and receipt in the target inbox are separate checks.

## Login session

Login accepts an activated user's email and password. The response follows the
contract by returning the email under `user.username`. The two host-only JWT
cookies use `HttpOnly`, `SameSite=Lax` and path `/`. Local HTTP runs with Secure
disabled. Set `JWT_COOKIE_SECURE=True` for HTTPS.

Access defaults to 30 minutes and refresh to one day. The course frontend
refreshes every 20 minutes. Refresh requires its cookie and returns the same
new access token in the response cookie and documented `access` field. Logout
requires the refresh cookie, expires both cookies and revokes that login.
Other sessions stay usable. Changing the password invalidates the tokens
previously issued for that account. The application validates trusted Origins
on login, refresh and logout.

## Password reset

Open **Forgot password?** in the separate frontend. For a local account, open
the reset link from the message in `.local/emails/`. After choosing a new
password, log in again. Links expire after `PASSWORD_RESET_TIMEOUT` seconds
and can be used once. Changing the password revokes existing API sessions.

## Add a video

In Django admin, open **Videos → Add video**. Enter the metadata and upload
an original video (MP4, MOV, MKV or WebM). After the save commits, the RQ
worker generates a JPEG thumbnail and 480p, 720p and 1080p HLS files.
The admin list shows each video's processing status. Once it is **Ready**,
the video appears in the signed-in catalog.

Use **Queue pending uploads or retry failed videos** in the admin to
process uploads from before this feature or retry after fixing a failure.
Check the worker messages with `docker compose logs backend`. Metadata
edits keep the existing output. Replacing the original queues a fresh
generation. Committed replacement and deletion remove the detached files.

Nginx serves thumbnails under `/media/thumbnail/`. Originals and HLS files
stay under `private_media/`. Sign in to the separate course frontend and
select a ready video to play it. The player can switch between 480p, 720p
and 1080p.

The playlist at `/api/video/{movie_id}/{resolution}/index.m3u8` references
relative segment URLs ending in `/`. Both playlist and segment requests
require a valid access cookie.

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

See [test results](postman/TEST_RESULTS.md) and the
[development diary](DEVELOPMENT_DIARY.md) for completed checks.

## Academy sources

- [Project checklist and seven user stories](https://docs.google.com/document/d/1kPE-vPrYwHa-YkFBCbtISCnaVDdQK6jh-AgYfFHvXQI/edit)
- [API documentation](https://cdn.developerakademie.com/courses/Backend/EndpointDoku/index.html?name=videoflix)
- [API contract data](https://cdn.developerakademie.com/courses/Backend/EndpointDoku/videoflix.doku.json)
- [Original Docker setup](https://github.com/Developer-Akademie-Backendkurs/material.videoflix-docker-files)

The supplied `backend.Dockerfile`, `backend.entrypoint.sh`, `docker-compose.yml`,
`nginx.conf` and `.dockerignore` are unchanged from Docker starter revision
`d7d4850fad03c9ad09eacb845f4dd2e4acacc9fa`. Existing source notices are retained.

The activation email follows the Academy design reference in
`EmailTemplates_Backend/Designvorlage confirm_email Videoflix.png` from the
separate frontend. Its logo URL points to that frontend's supplied `Logo.svg`;
no frontend source or assets are included here. The Academy learning license is
retained in [LICENSE.academy.md](LICENSE.academy.md) for the supplied design.
