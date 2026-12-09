# Videoflix API checklist

Checked against the [official endpoint contract](https://cdn.developerakademie.com/courses/Backend/EndpointDoku/videoflix.doku.json)
and the [project checklist](https://docs.google.com/document/d/1kPE-vPrYwHa-YkFBCbtISCnaVDdQK6jh-AgYfFHvXQI/edit).
Status: 9 December 2026. A checked operation has recorded contract tests;
it does not imply completion of later user stories or the server deployment.

- [x] POST `/api/register/`
- [x] GET `/api/activate/{uidb64}/{token}/`
- [ ] POST `/api/login/`
- [ ] POST `/api/logout/`
- [ ] POST `/api/token/refresh/`
- [ ] POST `/api/password_reset/`
- [ ] POST `/api/password_confirm/{uidb64}/{token}/`
- [ ] GET `/api/video/`
- [ ] GET `/api/video/{movie_id}/{resolution}/index.m3u8`
- [ ] GET `/api/video/{movie_id}/{resolution}/{segment}/`

| Operation | Request and exact successful response | Status and permission evidence |
| --- | --- | --- |
| Register | `email`, `password`, `confirmed_password`; response contains only `user: {id, email}` and `token`. | 201; no login required. Invalid input/duplicates 400 with a general message; foreign browser origin 403. Account remains inactive, password is hashed, no login cookies issued. |
| Activate | UID and token in URL; response `{"message": "Account successfully activated."}`. | 200 without login. Invalid, expired and reused links return 400; account becomes active exactly once. |

Evidence: [Day 2 test results](postman/TEST_RESULTS.md#day-2--9-december-2026),
Django tests in `auth_app/test_registration.py`, the account and email Postman
collections, and a real worker/mail/frontend activation check. Additional error
cases implement the checklist and access boundaries; the endpoint documentation
does not specify every registration error code. SMTP delivery and real inbox
receipt remain unverified; local file email delivery was verified.
