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
