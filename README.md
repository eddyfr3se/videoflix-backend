# Videoflix Backend

Django REST Framework backend for the Videoflix school project.

Entwickelt im Rahmen des Weiterbildungsprogramms der Developer Akademie GmbH.

## Quickstart

Requires Docker Compose, Git and Python 3. Use ports 8000 and 5500.

```bash
git clone https://github.com/eddyfr3se/videoflix-backend.git
cd videoflix-backend
cp .env.example .env
```

For an existing checkout, keep your current `.env`. Set unique local values
for `SECRET_KEY`, `DB_PASSWORD` and `DJANGO_SUPERUSER_PASSWORD`, and fill in the
[SMTP settings](#email). The backend starts with:

```bash
docker compose up --build -d
```

Open [Django admin](http://127.0.0.1:8000/admin/) and sign in with
`DJANGO_SUPERUSER_EMAIL` and `DJANGO_SUPERUSER_PASSWORD` from `.env`.

Run the separately supplied Academy frontend in a second terminal
from the backend directory:

```bash
python3 -m http.server 5500 --bind 127.0.0.1 --directory ../Videoflix_Frontend
```

Open <http://127.0.0.1:5500>. The frontend uses
<http://127.0.0.1:8000/api/>. See [Frontend setup](#frontend-setup) if you
still need the course files.

## Email

SMTP is the default. Keep the provider settings and credentials in `.env`.

| Variable | Value |
| --- | --- |
| `EMAIL_BACKEND` | `django.core.mail.backends.smtp.EmailBackend` |
| `EMAIL_HOST`, `EMAIL_PORT` | The provider's SMTP hostname and port |
| `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD` | The provider's username and password or app password |
| `DEFAULT_FROM_EMAIL` | A sender address authorized by the provider |
| `EMAIL_USE_TLS`, `EMAIL_USE_SSL` | STARTTLS typically uses `True`, `False` on port 587. Implicit TLS typically uses `False`, `True` on port 465. Follow the provider's settings. |

If an older `.env` selects the file backend, replace its `EMAIL_BACKEND`
with the SMTP value above. Apply changes with
`docker compose up -d --force-recreate backend`.

Register a fresh account and open its activation link from the recipient's
inbox. Sign in, then use **Forgot password?** and follow the reset link
from the second email. Both links open the separate frontend, so use the
same machine that serves it at `FRONTEND_BASE_URL`.

To capture mail during local integration checks, explicitly set
`EMAIL_BACKEND=django.core.mail.backends.filebased.EmailBackend`.
Messages are then written to `.local/emails/`. Django's test runner
captures messages in memory.

## Frontend setup

The course frontend is distributed separately under the Academy's license.
Keep its license and source notices with that copy.

```bash
git clone https://github.com/Developer-Akademie-Backendkurs/project.Videoflix.git ../Videoflix_Frontend
git -C ../Videoflix_Frontend checkout eec23e014aabefacb22c02dbf1532aa3857ddd75
```

## Storage and background work

- PostgreSQL stores application data. Redis DB 1 holds the cache and DB 0
  serves the RQ queue.
- The backend runs Gunicorn and the RQ worker. Nginx serves thumbnails from
  `media/`. Originals and HLS stay in `private_media/`.
- Registration creates an inactive account and queues email after commit.
  Activation and reset links can be used once. Their lifetime defaults to
  one day and can be set with `PASSWORD_RESET_TIMEOUT`.

## Login session

Login sets HttpOnly access and refresh cookies. The defaults are 30 minutes
for access and one day for refresh. Logout revokes the current session.
Resetting the password revokes sessions issued before the password change.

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

## Troubleshooting

```bash
docker compose config --quiet
docker compose ps
docker compose logs --tail=50 backend web
```

For missing mail, check the worker logs for SMTP errors and check the
recipient's spam folder. A registration response confirms account creation.
Confirm delivery in the recipient's mailbox.

If port 8000 is occupied, free it and recreate the web container with
`docker compose up -d --force-recreate web`. Use `docker compose stop` to
stop the stack while keeping its volumes.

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
