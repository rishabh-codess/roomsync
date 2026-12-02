# HTTP interface

RoomSync serves HTML using Django sessions. Every state-changing form uses POST and requires a CSRF token. An authenticated request may still return 403 or 404 when the account lacks permission to act on a resource.

| Method | Route | Behavior |
| --- | --- | --- |
| GET | / | Landing and recent public content |
| GET | /rooms/, /people/ | Discovery. Parameters include location, budget, move_in, sort and page. People also support occupation and lifestyle filters. |
| GET | /rooms/<id>/, /people/<id>/ | Public details when visible. Listing owners can see drafts. |
| GET | /images/<path>/ | Media access checked against resource visibility and blocks. |
| GET, POST | /register/, /login/, /password/reset/ | Account forms |
| GET, POST | /verify/<token>/ | Confirm a time-limited email verification token |
| POST | /logout/, /verify/resend/ | End session or send a new verification email |
| GET, POST | /onboarding/<step>/ | Update one of three member profile sections |
| GET | /dashboard/, /settings/ | Member account, history, and preferences |
| POST | /settings/privacy/, /settings/delete/, /settings/review/ | Manage discovery visibility, delete account, or submit a staff review request |
| GET, POST | /rooms/new/, /rooms/<id>/edit/ | Owner listing form |
| POST | /rooms/<id>/actions/<action>/ | Publish, unpublish, remove a photo or delete |
| POST | /save/<kind>/<id>/, /connect/<source>/<id>/ | Save discovery items or request a connection |
| POST | /connection/<id>/<action>/ | Accept, reject, withdraw, share email or stop sharing |
| POST | /block/<id>/, /unblock/<id>/ | Manage blocks against user IDs |
| GET, POST | /report/<kind>/<id>/ | Report a visible profile or listing |
| POST | /notifications/read/ | Mark notifications as read |
| GET | /staff/ | Django Admin with staff permissions |
| GET | /healthz/ | JSON readiness. HTTP 200 with ok or HTTP 503 with unavailable. |
