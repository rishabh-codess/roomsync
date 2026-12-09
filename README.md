# HOMIE

HOMIE helps adults in Delhi NCR find available rooms, meet potential roommates, and connect around shared housing preferences.

[![Django CI](https://github.com/rishabh-codess/roomsync/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/rishabh-codess/roomsync/actions/workflows/ci.yml)

[Open the HOMIE demo](https://roomsync-f9ns.onrender.com/). The free web service may take about a minute to wake up after inactivity.

![HOMIE homepage for Delhi NCR](docs/screenshots/home.png)

![Browse rooms on HOMIE](docs/screenshots/rooms.png)

## Run on Windows

Run the commands in PowerShell from the HOMIE directory. Use the full path to your Python 3.13 executable if the Windows launcher points to the Microsoft Store.

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py runserver
```

Open http://127.0.0.1:8000. Development uses SQLite unless you set a PostgreSQL `DATABASE_URL` in `.env`. The migration installs the Delhi NCR locality and amenity catalogs. Run `manage.py seed_demo_catalog` to add fictional listings and profiles. The Render preview runs that command automatically, and the discovery filters let visitors choose live or demo results. With default development settings, verification and password-reset links appear in the server console.

To access Django Admin, run `manage.py createsuperuser` with the same Python executable, then visit `/staff/`.

## Tests

The Django suite passes 120 tests with 88% application statement coverage. To reproduce the measurement, install `coverage` and run `python -m coverage run manage.py test`, followed by `python -m coverage report`.

```powershell
.\.venv\Scripts\python.exe manage.py check
.\.venv\Scripts\python.exe manage.py makemigrations --check --dry-run
.\.venv\Scripts\python.exe manage.py test
```

Set `DATABASE_URL` to a local PostgreSQL database to test the production database engine. Django creates and drops a separate test database. Use a local test role allowed to create databases.

## Deploy to Render

1. Push the repository to a Git provider and create a Render Blueprint from `render.yaml`. The Blueprint provisions a private Free Render PostgreSQL database for the preview. Free databases expire after 30 days. For a lasting deployment, move to a durable database before collecting real member data. See [Render Free limits](https://render.com/docs/free).
2. Configure SMTP using `EMAIL_HOST`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD` and `DEFAULT_FROM_EMAIL`. The default Django configuration uses port 587 with STARTTLS. The Free Render Blueprint sets port 2525 because Render blocks ports 25, 465 and 587 on Free web services. Choose a provider that supports STARTTLS on port 2525, or set the correct port on a compatible hosting plan. See [Render SMTP limits](https://render.com/articles/can-i-send-email-over-smtp-from-render).
3. Configure the AWS bucket, region, access key ID and secret access key for durable production media. Keep the bucket private and grant the application permission to read, write and delete objects there. Set `AWS_S3_ENDPOINT_URL` if using an S3-compatible provider that requires a custom endpoint. Render's local filesystem is ephemeral unless you configure a persistent disk and point `MEDIA_ROOT` at it.
4. For a custom domain, add it to `ALLOWED_HOSTS` and put the complete HTTPS origin in `CSRF_TRUSTED_ORIGINS`. The Blueprint generates `SECRET_KEY`. Keep it stable across deploys.
5. Back up the database before deploying changes. The provided Blueprint runs `collectstatic` and `migrate --noinput` during build. On paid Render web services, migrations can be moved to the pre-deploy command.
6. After deployment, check `/healthz/`, create the first staff user and exercise email verification, photo upload, visibility, and password reset using the deployed services.

### Create the first Render administrator

In the Render service's Environment page, add `ROOMSYNC_ADMIN_USERNAME`, `ROOMSYNC_ADMIN_EMAIL`, and `ROOMSYNC_ADMIN_PASSWORD`. Choose an unused username and email address and a strong, unique password. Use **Save, rebuild, and deploy**. The build creates the first superuser and leaves existing accounts untouched. After the build succeeds, sign in at `/staff/login/` and remove the three setup variables from Render. The account and its hashed password remain in PostgreSQL. Public registration creates ordinary member accounts.

## Operational scope

Verification badges confirm email ownership. Staff can review verification requests without collecting identity documents. Matching examines data members supply about their housing and household preferences. Compatibility ranking evaluates up to 500 filtered profiles and the dashboard scores up to 300 recent candidates. Use Newest or Lowest budget to page through the full discovery catalog. Public descriptions and photos are member-authored. Staff should review reports promptly. The landing photograph is an illustration and does not represent a listing.

[Product requirements](docs/PRD.md) · [Architecture](docs/ARCHITECTURE.md) · [Database schema](docs/DATABASE_SCHEMA.md) · [HTTP routes](docs/API_DOCUMENTATION.md) · [Roadmap](docs/DEVELOPMENT_ROADMAP.md)
