# Videoflix test results

Postman commands below record local runs. The collections and helper scripts
are kept in the developer workspace.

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

## Day 2 – 9 December 2026

### Django regression

```bash
docker compose exec -T backend python manage.py test --verbosity 1
docker compose exec -T backend python manage.py makemigrations --check --dry-run
docker compose exec -T backend python manage.py migrate --check
```

All 28 tests passed in 4.261 seconds against a separate PostgreSQL test database,
which Django removed afterwards. No migration changes or pending migrations.
The first run found HTML escaping in the text mail URL (`&amp;` instead of `&`);
the plain-text template was corrected and the regression passed afterwards.

The twenty added tests cover exact registration output, inactive/hashed account
storage, general input errors, case-insensitive duplicates and uniqueness races,
untrusted origins, stale login cookies, post-commit delivery and transaction
rollback, logged queue outages, activation success/reuse, malformed/unknown/
wrong-user/expired links, allowed methods and multipart mail/error handling.
Fast tests replace queue submission and capture mail locally; they are not
evidence of an actual worker or SMTP connection.

### Postman CLI

```bash
/Users/crauch/.local/bin/postman collection run postman/videoflix-setup.postman_collection.json --no-report-events --bail
/Users/crauch/.local/bin/postman collection run postman/videoflix-account.postman_collection.json --no-report-events --bail
python3 postman/prepare_activation.py
/Users/crauch/.local/bin/postman collection run postman/videoflix-email.postman_collection.json --environment .local/postman-email.environment.json --no-report-events --bail
```

| Collection | Requests | Assertions | Failed | Exit status |
| --- | ---: | ---: | ---: | ---: |
| Setup | 5 | 11 | 0 | 0 |
| Account registration/activation | 13 | 40 | 0 | 0 |
| Activation from actual local mail | 3 | 8 | 0 | 0 |
| Total | 21 | 59 | 0 | — |

The first account run stopped at request 6: its generated password contained
the same long identifier as the email and Django rejected it as too similar.
Independent runtime passwords fixed the test data; password validation remained
unchanged. The final account run passed all 13 requests. Dependent requests stop
on prerequisite failure. No runtime credentials/tokens/cookies are exported in
the collection files; the generated email environment stays local and ignored.

### Real worker and browser

- Registered a fresh fictitious account in the unchanged Academy frontend on
  port 5500 against Docker/Nginx on port 8000.
- Verified the account was inactive and Django password authentication rejected
  it. This was an authentication-backend check, not the unimplemented login API.
- The real RQ worker wrote one multipart activation email to `.local/emails/`.
  Its text link had the correct frontend host, activation page and UID/token
  query parameters. Opening that link in the browser showed
  `Account successfully activated.`; the stored account became active and
  Django password authentication then succeeded.
- Separately, `prepare_activation.py` registered another runtime account and
  obtained its link from the actual worker email. The email collection fetched
  the frontend HTML, activated through the API and rejected reuse with 400.
  Postman fetching HTML does not execute its JavaScript; the browser run above
  supplies that separate evidence.

Observed frontend defect: `shared/js/header.js`, `getHeaderTemplate()` has no
activation-page branch or fallback. `setHeaderTemplate()` inserts its undefined
return into `innerHTML`, so the activation header visibly contains `undefined`.
Activation still succeeded. No frontend files were modified; retain for the
later complete frontend review.

Registration and activation passed their API contract checks. SMTP handoff,
real inbox receipt, login API/JWT cookies, reset, video processing and streaming
remain unverified. These results do not establish full project acceptance.

## Day 3 – 10 December 2026

Django ran 39 tests on a temporary PostgreSQL database using
`docker compose exec -T backend python manage.py test --verbosity 1`.
The migration check reported no model changes or unapplied migrations. The
first run found a test harness error when restoring cookies. The harness was
corrected and all tests passed.

The 11 session tests cover login with active and inactive accounts, uniform
credential errors, access and refresh cookie flags, refresh after access
expiration, missing or invalid refresh cookies, trusted origins, individual
session revocation and invalidation on password change. A test-only route
exercises the default cookie authentication policy. The video route is pending.

Postman CLI locally ran the following collections with `--no-report-events
--bail`. The account and session collections generate fresh test credentials.
Email preparation used `python3 postman/prepare_activation.py` and the email
run used the generated local environment.

| Collection | Requests | Assertions | Failures |
| --- | ---: | ---: | ---: |
| Setup | 5 | 11 | 0 |
| Registration and activation | 13 | 40 | 0 |
| Cookie sessions | 12 | 37 | 0 |
| Activation from worker email | 3 | 8 | 0 |
| Total | 33 | 96 | 0 |

In Chrome via Playwright, a local active test account logged in through the
course frontend. The browser stored both HttpOnly cookies. Advancing its
clock by 20 minutes triggered the frontend's real refresh interval. The
request returned 200 and replaced the access cookie. Clicking Logout returned
200, removed both cookies and redirected to the login page. The dashboard's
video request stays outside this acceptance step because the video endpoint
is scheduled for Day 5.

## Day 4 – 10 December 2026

Django ran 48 tests on PostgreSQL using
`docker compose exec -T backend python manage.py test --verbosity 1`.
The migration checks found no model changes or unapplied migrations. The nine
new tests cover the account email response, RQ dispatch boundary, mail content,
expiration, malformed and reused links, password rules and session revocation.

Postman CLI ran five collections with `--no-report-events --bail`. The new
reset collection used a fresh test account, a link from the local RQ worker
email and the Cookie Jar. The old password and refresh cookie returned 401.
Password change and login with the new password returned 200. An invalid
token, invalid password data and a reused link returned 400.

| Collection | Requests | Assertions | Failures |
| --- | ---: | ---: | ---: |
| Setup | 5 | 11 | 0 |
| Registration and activation | 13 | 40 | 0 |
| Cookie sessions | 12 | 37 | 0 |
| Activation from worker email | 3 | 8 | 0 |
| Password reset | 13 | 16 | 0 |
| Total | 46 | 112 | 0 |

In Chrome via Playwright, the original frontend sent a reset request for a
separate test account. The RQ worker wrote the multipart reset email to the
local file backend. Its link opened the password form. The API accepted the
new password and the frontend signed in with it. SMTP delivery to an external
inbox remains unverified.

## Day 5 – 10 December 2026

- Docker built with the pinned Pillow dependency and applied
  `movie_storage.0001_initial` to PostgreSQL.
- Django passed 54 tests. The six new tests cover staff upload and edit,
  file validation, separate public and private storage paths, access cookies,
  read-only methods, and the empty and populated catalog. Migration and
  dependency checks passed.
- The local video-catalog collection passed 7 requests and 12 assertions.
  It checked 401 before login and after logout, the six catalog fields,
  newest-first ordering, a 200 PNG thumbnail and 404 for the original's
  hypothetical public media URL.
- In Chrome, a two-second FFmpeg test pattern and its cover were uploaded in
  the Django admin. The Academy frontend requested the catalog with a real
  login cookie and rendered the Drama thumbnail. The first browser check
  found two links to the same saved admin entry. Targeting the results table
  resolved the selector and confirmed the existing upload.
- The documented 500 is a general server-error response. The run did not
  deliberately interrupt the database to simulate it. Encoding jobs and HLS
  playback remain outside the scope of this stage.

## Day 6 – 10 December 2026

- Applied `movie_storage.0002` and restarted the backend and its RQ worker.
  `docker compose exec -T backend python manage.py test --verbosity 1`
  passed 63 tests. Migration and dependency checks passed.
- The nine new tests cover post-commit scheduling and rollback, duplicate
  jobs, failure and retry, replacement and deletion cleanup, stale worker
  results and concurrent metadata edits. The first run exposed a mocked
  function in the queue-failure test. The test now invokes the real function
  with a simulated connection failure.
- The running RQ worker processed a generated five-second clip with audio.
  FFprobe verified H.264 in 854×480, 1280×720 and 1920×1080 with two readable
  segments per rendition. The render produced a valid JPEG. A metadata edit
  kept the finished generation. A corrupt replacement failed and left no
  partial rendition. A valid replacement succeeded. Deleting the fixture
  removed its source, thumbnail and HLS files.
- Postman verified the processed catalog again with 7 requests and 12
  assertions. The generated thumbnail returned 200 as JPEG. An HTTP probe
  against the public Nginx media path for the private playlist returned 404.
- Eight API operations remain verified. The HLS outputs were probed locally.
  HTTP streaming and player playback are planned for Day 7.

## Day 7 – 11 December 2026

- Django ran 68 tests against PostgreSQL. The five new tests cover access
  cookies, all three playlist and segment pairs, media types, credentialed
  CORS, cache protection, missing or pending files and logout.
- The local HLS Postman collection passed 17 requests and 35 assertions.
  It followed relative segment URLs from each real playlist, verified
  `application/vnd.apple.mpegurl` and `video/MP2T`, and checked 401 without
  a valid session and 404 for missing or unsupported resources. Public
  Nginx aliases for the original and the private playlist returned 404.
- Chrome and Playwright opened a twelve-second test clip produced by the
  running RQ worker and FFmpeg. The unchanged course frontend requested
  the protected playlist and segments with the login cookie. The overlay
  decoded frames at 854×480, 1280×720 and 1920×1080. After seeking to 8.5
  seconds, playback continued and the third segment had returned 200.
- All ten API operations are verified locally. Fullscreen, the full
  frontend checklist and the server deployment have separate stages.

## Day 8 – 11 December 2026

Browser check against the unchanged Academy frontend from revision
`eec23e014aabefacb22c02dbf1532aa3857ddd75`, the local Docker backend,
and the running RQ worker. Chrome ran on desktop and with a 390 × 844
touch viewport. The catalog contained three processed clips in two genres.

| User story | Browser evidence | Open items |
| --- | --- | --- |
| 1. Registration | Login and registration links worked. Registration returned 201, an inactive account received 401 on login, the activation link from the local RQ email returned 200, and duplicate registration showed a generic 400 error. | The submit button stays enabled with empty fields or missing confirmation. The activation header shows `undefined`. |
| 2. Login | Successful login returned 200, set both HttpOnly cookies and opened the dashboard. An unknown email and a wrong password produced the same 401 response. Both registration and password-reset links worked. | |
| 3. Logout | The dashboard control returned 200, removed both session cookies and navigated to login. The catalog subsequently returned 401. | |
| 4. Password reset | Known and unknown addresses received the same 200 response and UI message. The local RQ email contained matching HTML and plain-text links. Confirmation returned 200, the old password received 401 and the new password logged in. The generated HTML fit the 390 px Chrome viewport. | Mail delivery was verified with the local file backend. The HTML layout was checked in Chrome. |
| 5. Video dashboard | The hero played the newest video. Three thumbnails loaded, and the two genre rows followed descending creation date. Selecting a card displayed its title in the hero. | Titles are in image alt text and the selected hero, with no visible labels on individual cards. |
| 6. Playback | Chrome decoded 480p, 720p and 1080p after manual quality selection. Each quality returned 200 for a playlist and a segment. Keyboard play and pause worked. Playback continued after seeking forward to 8.2 s and back to 2.2 s. The native fullscreen button opened the overlay video in fullscreen, and exiting fullscreen restored the page. | |
| 7. Legal information | Both footer links opened their pages. Both pages fit the 390 px viewport. | The privacy page contains sample copy, and the imprint contains sample contact details. Deployment requires the real information. |

At 390 × 844, registration, login, dashboard, player, privacy and imprint fit
the viewport without page-level horizontal overflow. The desktop Chrome
touch emulation also verified dashboard selection, 720p playback, closing the
player and logout.

Frontend source locations for the findings:

- `pages/auth/register.html` and `shared/js/auth.js` define the submit control
  and validate when it is used.
- `shared/js/header.js`, `getHeaderTemplate()` has no activation-page case.
- `pages/video_list/video_list.js`, `videoTemplate()` renders thumbnail
  alt text without a visible card title.
- `pages/privacy/index.html` and `pages/imprint/index.html` contain the
  legal placeholders.

### Day 8 follow-up

Rechecked the three UI fixes in the separate local course frontend.

- Registration remained disabled for a blank form, invalid email, missing or
  mismatched confirmation, missing consent and a short password. Correcting
  the fields re-enabled the button on desktop and at 390 × 844. Submitting
  valid data in Chrome returned 201.
- The link from the actual local RQ activation email returned 200. The
  activation header displayed a working login link and the page redirected to
  login after successful activation.
- Each video card showed its title in both the genre row and the newest row.
  Selecting a card updated the hero and player titles. The selected video
  played at 720p on desktop and at 390 × 844. The mobile dashboard had no
  page-level horizontal overflow.

The final hand-in uses the local Docker setup and the backend repository.

## Day 9 – 12 December 2026

Django ran 68 tests in Docker against the PostgreSQL test database. All passed.
`manage.py check` and `makemigrations --check --dry-run` also passed.

| Local Postman collection | Requests | Passing assertions |
| --- | ---: | ---: |
| Setup | 5 | 11 |
| Account | 13 | 40 |
| Sessions | 12 | 37 |
| Activation email | 3 | 8 |
| Password reset | 13 | 16 |
| Video catalog | 7 | 12 |
| Protected HLS | 17 | 35 |
| **Total** | **70** | **159** |

| API operation | Verified result |
| --- | --- |
| `POST /api/register/` | 201 with user and activation token, no login cookies. Invalid or duplicate data returned 400. |
| `GET /api/activate/{uidb64}/{token}/` | 200 with the activation message, including a real local mail link. Invalid or reused link returned 400. |
| `POST /api/login/` | 200 with the documented user response and two HttpOnly cookies. Wrong credentials or inactive account returned 401. |
| `POST /api/logout/` | 200 with both cookies expired and the session revoked. Missing refresh cookie returned 400. |
| `POST /api/token/refresh/` | 200 with matching access token in the response and cookie. Missing cookie returned 400 and invalid or revoked cookie returned 401. |
| `POST /api/password_reset/` | 200 with the same response for known and unknown addresses. Missing email returned 400. |
| `POST /api/password_confirm/{uidb64}/{token}/` | 200 using the link from the local worker email. Invalid or reused links and invalid passwords returned 400. The new password worked and the old session and password were rejected. |
| `GET /api/video/` | 200 with the six documented fields, newest first. 401 without a session and after logout. The JPEG thumbnail loaded through Nginx. |
| `GET /api/video/{movie_id}/{resolution}/index.m3u8` | 200 with a VOD playlist per quality and protected segment links. Missing or unsupported resources returned 404 and unauthenticated requests returned 401. |
| `GET /api/video/{movie_id}/{resolution}/{segment}/` | 200 with nonempty MPEG-TS and private caching. Missing segment returned 404 and unauthenticated requests returned 401. |

The browser check uploaded a generated clip through Django admin. The running
RQ worker and FFmpeg processed it. A normal viewer loaded the catalog and
generated thumbnail in the course frontend. Chrome decoded 480p, 720p and
1080p and continued playing after seeking to 8.5 seconds.

Email delivery used the local file backend. The generic catalog 500 listed in
the endpoint documentation was outside the exercised cases.

## Day 10 – 13 December 2026

- A fresh GitHub clone with a new `.env` and separate Docker volumes started
  PostgreSQL, Redis, the backend and Nginx on the documented port 8000.
  Migrations and initial admin creation succeeded. The admin page and CSS
  returned 200. Redis cache DB 1 and queue DB 0 were checked.
- Django passed all 68 tests again. The system check, migration checks and
  `pip check` passed. The seven Postman collection results are recorded
  under Day 9.
- A live HTTP check in the clean stack exercised all ten API operations,
  including activation and password reset with the actual local worker
  emails, login, refresh, logout and denied catalog access after logout.
- The worker processed a generated clip with FFmpeg. The fresh catalog and
  generated JPEG loaded. The HTTP check followed a playlist segment in
  480p, 720p and 1080p. Browser playback was verified on Day 9.
- All five supplied Docker files matched the pinned Academy starter byte
  for byte. The repository was readable without an authenticated GitHub
  session. The current hand-in branch contains the backend and documentation.

## Review follow-up – 14 December 2026

- Django discovered all 68 tests in the new app-level test packages.
  All passed against PostgreSQL. `manage.py check` passed.
- All seven Postman collections passed again with 70 requests and 159
  assertions across all ten API operations. The running RQ worker wrote
  activation and reset messages to the explicitly configured local file
  backend for these collections.
- With Django's SMTP backend, a local SMTP receiver accepted both the
  activation and reset messages. Both contained the expected links in
  plain text and HTML. The separate [live GMX check](#live-gmx-mailbox-check)
  below verifies delivery to an external inbox.
- A fresh Django admin upload reached Ready via RQ and FFmpeg. A viewer
  loaded the generated thumbnail and played 480p, 720p and 1080p in Chrome.
  Playback continued after seeking to 8.5 seconds.

### Live GMX mailbox check

- The activation message was visible in the GMX inbox. Opening its link in
  the course frontend activated the test account. Login and logout both
  returned 200.
- The password-reset request returned 200. The new reset message was visible
  in the same GMX inbox. The delivered link changed the test account's
  password in the course frontend. The login API returned 200 with the new
  password and 401 with the old one.
