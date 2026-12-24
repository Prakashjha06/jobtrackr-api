# JobTrackr API

A REST API, built with **Django** and **Django REST Framework**, for tracking job applications from wishlist to offer. Each user keeps their own companies, applications and interviews. Every status change is checked against the pipeline rules and saved to a history log, and a stats endpoint reports where applications stand and how many got a reply.

![CI](https://github.com/Prakashjha06/jobtrackr-api/actions/workflows/ci.yml/badge.svg)

## Features

- **Token authentication**: register, log in and get an API token; every endpoint after that needs one.
- **Per-user data**: users only ever see their own records. Another user's record returns `404`, and you can't attach your data to someone else's company or application.
- **Status pipeline with rules**: `wishlist → applied → interviewing → offer`, plus `rejected` and `withdrawn`. Moves that aren't allowed (for example `wishlist → offer`) are refused with a clear message.
- **Status history**: every move is saved with a timestamp, and the detail view shows the history and the statuses an application can move to next.
- **Interviews**: schedule rounds per application, record outcomes, and list upcoming interviews.
- **Search, filters, ordering and pagination** on every list.
- **Pipeline stats**: counts per status and the response rate, worked out in a single SQL query.
- **Interactive API docs** (OpenAPI / Swagger) at `/api/docs/`.
- **45 unit and API tests, 98% coverage**, run in CI on Python 3.11 and 3.12 with linting and a missing-migrations check.

## Tech stack

Python 3.11+ · Django 5.2 · Django REST Framework · django-filter · drf-spectacular · SQLite · Ruff · coverage.py · GitHub Actions

## Architecture

The code is split into layers so each one has a single job and can be tested on its own:

```mermaid
flowchart LR
    Client -->|HTTP + token| Views
    Views -->|validate input| Serializers
    Views -->|write| Services
    Views -->|read| Selectors
    Services --> Models
    Selectors --> Models
    Models --> DB[(SQLite)]
```

| Layer | File | Job |
| --- | --- | --- |
| Views | `apps/tracker/views.py` | HTTP only: pick the serializer, call a service or selector, return a response. |
| Serializers | `apps/tracker/serializers.py` | Validate and shape JSON (ownership checks, salary range, status rules on create/update). |
| Services | `apps/tracker/services.py` | Business rules that change data: create an application, move it along the pipeline, log the move. |
| Selectors | `apps/tracker/selectors.py` | Read queries, always scoped to one user and optimised with `select_related`, `prefetch_related` and `annotate`. |
| Models | `apps/tracker/models.py` | Tables, database constraints and indexes. |
| Shared | `apps/core/` | A timestamp base model, an "owned objects only" serializer field and a user-scoped queryset mixin. |

### Design decisions

- **Business rules live in `services.py`, not in views.** The same `change_status()` is used by the API, the seed command and the tests, so the rules can't drift apart.
- **Status changes have their own endpoint.** `PATCH` can't change `status`; you `POST /applications/{id}/status/` instead. That way every move is checked and logged.
- **Database constraints back up validation.** Company names are unique per user (ignoring case) and `salary_min ≤ salary_max` is a `CheckConstraint`, so bad data can't get in even if it bypasses the API.
- **Fixed query counts.** The application list runs the same number of queries for 1 row or 1,000 rows; a test checks this. Stats use one `aggregate()` with conditional counts instead of one query per status.
- **Race-safe status moves.** `change_status()` re-reads the row with `select_for_update()` inside a transaction, so on PostgreSQL two requests can't both move it from the same status.

## Getting started

```bash
git clone https://github.com/Prakashjha06/jobtrackr-api.git
cd jobtrackr-api
python -m venv .venv
# Windows: .venv\Scripts\activate    macOS/Linux: source .venv/bin/activate
pip install -r requirements-dev.txt
python manage.py migrate
python manage.py seed_demo        # optional: demo user "demo" with sample data; prints a token
python manage.py runserver
```

Then open <http://127.0.0.1:8000/api/docs/> to try every endpoint in the browser.

Settings are read from environment variables; see [.env.example](.env.example).

## API overview

All endpoints except register, token and docs need the header `Authorization: Token <your-token>`.

| Method | Endpoint | Description |
| --- | --- | --- |
| POST | `/api/auth/register/` | Create an account; returns the user and a token |
| POST | `/api/auth/token/` | Log in with username and password; returns a token |
| GET | `/api/auth/me/` | The signed-in user |
| GET, POST | `/api/companies/` | List (search, order) or add companies |
| GET, PUT, PATCH, DELETE | `/api/companies/{id}/` | One company |
| GET, POST | `/api/applications/` | List or add applications |
| GET, PUT, PATCH, DELETE | `/api/applications/{id}/` | One application, with history and interviews |
| POST | `/api/applications/{id}/status/` | Move an application to a new status |
| GET | `/api/applications/stats/` | Counts per status and response rate |
| GET, POST | `/api/interviews/` | List or schedule interviews |
| GET | `/api/interviews/upcoming/` | Pending interviews from now on |
| GET | `/api/docs/` | Swagger UI |

Application list filters: `?status=applied&work_mode=remote&company=3&applied_after=2026-12-01&search=django&ordering=-applied_on&page=2`

### Example

```bash
# Register and keep the token
curl -X POST http://127.0.0.1:8000/api/auth/register/ \
  -H "Content-Type: application/json" \
  -d '{"username": "prakash", "password": "a-strong-password"}'

# Add a company, then an application
curl -X POST http://127.0.0.1:8000/api/companies/ -H "Authorization: Token <token>" \
  -H "Content-Type: application/json" -d '{"name": "Acme Software"}'
curl -X POST http://127.0.0.1:8000/api/applications/ -H "Authorization: Token <token>" \
  -H "Content-Type: application/json" \
  -d '{"company": 1, "role_title": "Django Developer Trainee", "status": "applied"}'

# Move it to interviewing
curl -X POST http://127.0.0.1:8000/api/applications/1/status/ -H "Authorization: Token <token>" \
  -H "Content-Type: application/json" -d '{"status": "interviewing"}'
```

## Tests and code quality

```bash
coverage run manage.py test     # 45 tests
coverage report                 # fails below 90%
ruff check . && ruff format --check .
```

| Test file | Covers |
| --- | --- |
| `tracker/tests/test_services.py` | Pipeline rules, history logging, `applied_on` handling, final statuses |
| `tracker/tests/test_selectors.py` | Stats maths, single-query stats, upcoming interviews |
| `tracker/tests/test_api_applications.py` | CRUD, ownership (404s and 400s), filters, search, status endpoint, query count |
| `tracker/tests/test_api_companies_interviews.py` | Case-insensitive unique names, counts, interview ownership |
| `accounts/tests/test_api.py` | Register, password rules, login, `/me` |
| `tracker/tests/test_seed_command.py` | Demo data command can run twice safely |

## What I'd build next

- PostgreSQL and a Docker Compose setup for local development
- JWT auth with refresh tokens (`djangorestframework-simplejwt`)
- Email reminders the day before an interview (Celery or a scheduled management command)
- A small React or Django-templates front end on top of the API
- Rate limiting on the auth endpoints
