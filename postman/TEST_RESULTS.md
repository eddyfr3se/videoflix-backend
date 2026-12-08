# Videoflix test results

## Day 1 – 8 December 2026

### Django and container checks

Executed against the original Docker setup with PostgreSQL and Redis:

```bash
docker compose config --quiet
docker compose up --build -d
docker compose exec -T backend python manage.py check
docker compose exec -T backend python manage.py makemigrations --check --dry-run
docker compose exec -T backend python manage.py migrate --check
docker compose exec -T backend python manage.py test --verbosity 2
docker compose exec -T backend python -m pip check
docker compose exec -T backend ffmpeg -version
```

| Check | Observed result |
| --- | --- |
| Docker build | Completed successfully with the original Dockerfile. |
| First web startup | Port 8000 was already reserved by another local container. A retry left web without working network attachment; Nginx reported the backend host missing. |
| Corrected web startup | After freeing port 8000, `docker compose up -d --force-recreate web` succeeded. Postman then reached Nginx/Django on port 8000. |
| System check | No issues. |
| Migration consistency | No changes detected; no pending migrations. |
| Dependency check | No broken requirements. |
| FFmpeg availability | FFmpeg 9.1 executable present; no video conversion performed. |
| Django tests | Eight tests passed in 0.850 seconds. Separate `test_videoflix_db` created and removed. |

The eight tests cover normalized email, inactive defaults, password hashing,
case-insensitive database uniqueness even when model saving is bypassed,
missing email, starter-compatible superuser creation, required superuser flags,
email authentication/activation and custom admin list/add pages.

An additional local Django shell check used the real running services:

- PostgreSQL `SELECT 1` returned 1.
- Redis cache set/get/delete succeeded; the temporary key was deleted.
- Cache connection used Redis DB 1; RQ connection used DB 0.
- The running RQ worker executed `operator.add(20, 22)` and returned 42.
  The completed temporary job was deleted afterwards.

This verifies the worker connection, not the later video pipeline. One internal
HTTP probe using the Docker service name received HTTP 400 because that internal
hostname was not in ALLOWED_HOSTS. The intended host URL was then verified by
Postman. No host allowance was broadened for that probe.

### Postman CLI

Collection: `videoflix-setup.postman_collection.json`.

```bash
/Users/crauch/.local/bin/postman collection run postman/videoflix-setup.postman_collection.json --no-report-events --bail
```

Postman CLI version: 1.73.0. Local run exited with status 0. The CLI printed
notices about missing cloud login credentials; the local requests and assertions
ran successfully. No Postman cloud result publication is claimed.

| Requests | Assertions | Passed | Failed | Request errors |
| ---: | ---: | ---: | ---: | ---: |
| 5 | 11 | 11 | 0 | 0 |

| Request | Expected and observed result |
| --- | --- |
| GET `/admin/login/` | 200, HTML login form with CSRF field. |
| GET `/admin/`, redirects disabled | 302 to `/admin/login/?next=/admin/`. |
| OPTIONS `/api/video/`, trusted frontend Origin | 200, exact allowed origin and credentials header. |
| OPTIONS `/api/video/`, foreign Origin | No `Access-Control-Allow-Origin` permission. |
| GET frontend on port 5500 | 200, page contains Videoflix. |

The CORS preflight is handled by middleware before URL resolution. It does not
prove that GET `/api/video/` exists or is protected. CORS permission is also
distinct from the Origin checks planned for account-changing API requests.

### Scope and remaining checks

No account/video API operation is complete. No registration, activation mail,
JWT-cookie, password-reset, upload, conversion, playlist, segment or player
acceptance result is claimed. Account, email and HLS collections follow later.
The frontend start page was also opened in a browser: headline, login/sign-up
controls and privacy/imprint links were visible. No account flow was submitted.
A fresh clone installation and final submission checks remain scheduled.
