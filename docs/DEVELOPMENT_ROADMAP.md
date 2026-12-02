# Implementation checklist

| Phase | Status | Deliverable and verification |
| --- | --- | --- |
| 1. Foundation | Complete | Product, schema, architecture, Python dependencies and initial Django migrations. |
| 2. Design and landing | Implemented | Shared navigation, responsive design, live featured content, FAQ and safety guidance. The browser preview verified the landing page and a Saket locality search. |
| 3. Accounts and onboarding | Complete | Account registration, email confirmation, login, reset and three onboarding forms. Covered by integration tests. |
| 4. Profiles | Complete | Profile, preference and photo forms, visibility controls and access-checked photos. Covered by integration tests. |
| 5. Listings | Complete | Owner-only editing, publishing, photo management and visibility. Listing lifecycle and invalid uploads are tested. |
| 6. Discovery | Complete | Search, budgets, move-in dates, occupation, lifestyle, sorting and pagination. Search and filtering are covered by integration tests. |
| 7. Matching | Complete | Weighted score, per-factor breakdown and explanations. Tests cover configurable weights, partial overlap and unanswered preferences. |
| 8. Connections | Complete | Unique request pairs, response actions, saved items, notifications and separate contact-sharing consent. Covered by workflow tests. |
| 9. Safety and moderation | Implemented | Blocking, reports, staff queues and audit history, guarded form actions, privacy and deletion. Integration tests cover blocking, reports, CSRF and object-level permissions. |
| 10. Release preparation | Local checks passed | Render Blueprint, Gunicorn, health endpoint and production static build. Migrations and all nine tests passed on SQLite and PostgreSQL 18. Live deployment requires production database, mail and media configuration. |

Use the Windows instructions in [the README](../README.md) at every phase. For a complete deployment, verify the production database, email delivery, media storage and the health endpoint on the selected host.

Commands run for final verification included manage.py check, manage.py makemigrations --check --dry-run, manage.py migrate --noinput, manage.py test, manage.py check --deploy, manage.py collectstatic --noinput and node --check static/roomsync.js. Production deployment checks reported opt-in HSTS subdomain and preload warnings. These settings depend on the chosen domain and are left disabled.
