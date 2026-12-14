# Development diary

## Day 1 – 8 December 2026

- Created the standalone Django backend using the unchanged Academy Docker
  setup, Python 3.12, PostgreSQL, Redis and the supplied RQ worker startup.
- Added the initial custom user migration before database initialization:
  unique normalized email, inactive normal accounts and an active superuser
  compatible with the starter's username argument. The frontend is separate.
- Passed eight Django tests on a temporary PostgreSQL test database; system,
  migration and dependency checks passed. Verified real database/cache access,
  cache/queue database separation and a real RQ job returning 42.
- Ran the setup Postman collection: five requests and eleven assertions passed.
  Verified original Docker file bytes and Git exclusions. Startup initially
  encountered a port conflict; freeing port 8000 and recreating web resolved it.
- Public API operations and video processing remain unimplemented. Next:
  registration and activation, after clarifying the documented token body field.

## Day 2 – 9 December 2026

- Added registration and single-use email activation with the documented fields,
  response bodies and status codes. Normal accounts remain inactive; invalid
  input uses one general message. Activation tokens are returned as documented.
- Added post-commit RQ mail delivery, text/HTML templates, link timeout and
  controlled invalid/reused links. Captured local worker mail; no SMTP claim.
- Passed all 28 Django tests on PostgreSQL. Postman setup/account/email runs
  passed 21 requests and 59 assertions. Verified browser registration and
  activation using the link from the real worker email.
- Corrected text-link escaping and independent runtime test passwords after
  failed first checks. Recorded the frontend's unrelated activation-header
  `undefined` display; no frontend files changed.
- Checked off two API operations. Login, cookies and logout remain for Day 3;
  server deployment remains a final-stage task.

## Day 3 – 10 December 2026

- Added email login, cookie refresh and logout. Checked the exact response
  bodies and the documented missing-refresh-cookie behavior.
- Added per-login revocation and password-change invalidation. The access
  cookie lasts 30 minutes by default alongside the frontend's 20-minute timer.
- Passed 39 Django tests on PostgreSQL and 33 Postman requests with 96
  assertions across four collections. Verified automatic refresh and logout
  in Chrome with the course frontend.
- Checked off five of ten operations. Password reset follows in Day 4.

## Day 4 – 10 December 2026

- Added password reset and confirmation. All valid email addresses get the
  same response. The RQ worker sends local mail for eligible accounts.
- Added single-use links and revocation of existing API sessions when a
  password changes.
- Passed 48 Django tests and 46 Postman requests with 112 assertions.
  Verified the reset form, worker email and new login in Chrome.
- Verified seven of ten API operations. Video catalog and streaming remain.

## Day 5 – 10 December 2026

- Added video metadata, categories and staff uploads in Django admin.
  Original files stay private and thumbnails are served by Nginx.
- Added the cookie-protected catalog with the six contract fields and
  newest-first ordering. Entries appear once a thumbnail is present.
- Passed 54 Django tests and 7 new Postman requests with 12 assertions.
  Uploaded a generated clip in the admin and confirmed its thumbnail
  appeared under Drama in the course frontend.
- Verified eight of ten API operations. Video processing and HLS follow.

## Day 6 – 10 December 2026

- Queued video uploads after commit and added processing status and retry
  to the admin. Metadata changes leave the current generation in place.
- Generated JPEG thumbnails and private 480p, 720p and 1080p HLS files
  with FFmpeg. The catalog displays completed videos.
- Verified real RQ processing, a corrupt input, source replacement and
  deletion. Passed 63 Django tests and 12 Postman assertions.
- Kept the API tally at eight of ten. Protected playback is the next stage.

## Day 7 – 11 December 2026

- Added protected HLS playlist and binary segment endpoints for ready videos.
  Playlist links use the trailing slash expected by the segment route.
- Passed 68 Django tests and 17 Postman requests with 35 assertions.
  The public Nginx media path returned 404 for original and HLS files.
- Played a worker-generated clip in the original course player in Chrome.
  Verified all three resolutions, quality switching and playback after seeking.
- Verified all ten API operations locally. The broader frontend check follows.

## Day 8 – 11 December 2026

- Checked all seven user stories in the original course frontend. Used a new
  test account and followed the activation and reset links from local RQ emails.
- Verified login, logout and denied catalog access after logout. Checked the
  dashboard with three videos in two genres, newest first.
- Played all three resolutions in Chrome and checked pause, seeking and the
  native fullscreen button. Tested the player and legal pages at 390 × 844.
- Recorded the remaining frontend issues in the test report. The backend and
  the course frontend were unchanged.

### Day 8 follow-up

- Fixed the registration button, activation header and card titles in the
  separate local course frontend.
- Rechecked registration, activation from a local email, card selection and
  720p playback in Chrome, including the 390 × 844 touch viewport.
- Kept the final hand-in to the local Docker check and the backend GitHub link.

## Day 9 – 12 December 2026

- Passed all 68 Django tests on PostgreSQL. Django reported no system
  check issues and no pending model changes.
- Rechecked all ten API operations with seven local Postman collections.
  All 70 requests and 159 assertions passed, including activation and reset
  links from the running RQ worker.
- Uploaded a generated clip in the Django admin. The worker processed it,
  and a normal viewer played all three HLS qualities and sought forward.
- Recorded the endpoint results in the test report. The fresh-checkout
  hand-in check follows on Day 10.

## Day 10 – 13 December 2026

- Cloned the GitHub backend and started all four Docker services using a
  fresh local environment and separate volumes. Moved setup to the top of
  the README.
- Passed 68 Django tests and rechecked all ten API operations on the clean
  checkout, including both worker emails and the three HLS qualities.
- Verified the original Docker files and the backend-only contents of the
  current hand-in branch. Confirmed the repository opens without signing in.

## Review follow-up – 14 December 2026

- Set SMTP as the default and kept local file capture available for tests.
  Shortened the README and separated startup from troubleshooting.
- Moved the tests into app-level packages. Passed all 68 Django tests and
  159 Postman assertions across all ten API operations.
- Verified both messages with a local SMTP receiver and repeated the admin
  upload and browser playback. Delivery to an external inbox is pending.

### Live mailbox check

- Confirmed delivery of the activation and password-reset emails to a real
  GMX inbox. Activation succeeded via the delivered link, and the activated
  test account logged in successfully.
- Completed the reset using the delivered link. Login returned 200 with
  the new password and 401 with the old one.
