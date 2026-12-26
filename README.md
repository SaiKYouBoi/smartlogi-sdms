# SmartLogi SDMS

FastAPI backend for `project.md`, organized as router → service → repository.
It manages senders, recipients, couriers, zones, parcels, delivery history,
JWT authentication, role permissions, and support chat through an HTTP model API.
Swagger at `/docs` is the interactive API interface; there is no separate frontend.

## Run with your Conda environment

```bash
conda activate smartlogi
python -m pip install -r requirements-dev.txt
```

For a new environment, use `conda create -n smartlogi python=3.15` first.
`requirements.txt` declares dependencies; `requirements.lock` pins the tested
runtime versions, including transitive dependencies. Docker uses the lock file.

Copy `.env.example` to `.env` only if `.env` does not already exist. Set a local
PostgreSQL password and `JWT_SECRET_KEY`. Generate each with:

```bash
python -c 'import secrets; print(secrets.token_urlsafe(48))'
```

Keep the generated values in `.env`. The example JWT placeholder is deliberately
rejected at startup. Generated URL-safe passwords work directly in `DATABASE_URL`;
URL-encode reserved characters if you choose your own database password.

```bash
docker compose up -d --wait db
python -m alembic upgrade head
python -m app.modules.auth.bootstrap
python -m uvicorn app.main:app --reload
```

The bootstrap command prompts for the first manager's email and password. It
refuses to create a second manager. Open http://127.0.0.1:8000/docs and use your
account credentials in the browser's Basic authentication prompt. Then call
`POST /auth/login` and paste its access token into Swagger's **Authorize** dialog.
Business API requests use `Authorization: Bearer <access_token>`.

## Run the backend and database in Docker

```bash
docker compose build backend
docker compose up -d --wait db
docker compose run --rm backend python -m alembic upgrade head
docker compose run --rm backend python -m app.modules.auth.bootstrap
docker compose up -d backend
docker compose logs -f backend db
```

Migrations are explicit; application workers never run them. On later upgrades,
run `alembic upgrade head` before starting the updated backend. PostgreSQL has a
persistent volume and healthcheck, and the backend waits for it to be healthy.
`docker compose down` stops the stack and retains its database volume.

The API listens on http://127.0.0.1:8000 (override `API_PORT` in `.env`).
`/health` requires a valid access token. `/docs` and `/openapi.json` require account
credentials. Only registration, login, and the public tracking route are public.
For another environment file, set `ENV_FILE` and pass the same path to Compose's
`--env-file` option.

## Main workflows

- **Manager:** create zones, recipients and courier profiles; create courier login
  accounts at `/api/v1/courier-accounts`; assign a parcel using
  `PUT /api/v1/parcels/{id}/assignment`. The courier must cover the parcel's zone.
- **Sender:** register at `/auth/register`; list zones at `/api/v1/me/zones`;
  create a request at `/api/v1/parcels`; view own parcels at `/api/v1/me/parcels`.
  The sender is always taken from the access token.
- **Courier:** view assigned parcels at `/api/v1/me/parcels`, then update status
  at `PATCH /api/v1/parcels/{id}/status`.
- **Recipient:** use `GET /public/colis/{id}/statut` without a login. It returns
  only status, last update date, and destination city.

Example sender request with a new recipient:

```json
{
  "description": "Books",
  "weight": "2.500",
  "priority": "normal",
  "destination_city": "Casablanca",
  "zone_id": 1,
  "recipient": {
    "first_name": "Amina",
    "last_name": "Example",
    "email": "amina@example.com",
    "phone": "0612345678",
    "address": "Casablanca"
  }
}
```

Supply either `recipient` details or an existing `recipient_id`, never both.
Recipient creation, parcel creation and initial history are one transaction.
Managers can create requests for a sender at `/api/v1/parcels/for-sender`.

Status changes contain `expected_status`, `status`, and an optional `comment`:

```json
{"expected_status": "created", "status": "collected", "comment": "Collected"}
```

Allowed steps are `created → collected → in stock → in transit → delivered`.
Skipping/reversing steps or updating from a stale expected status returns `409`.
Retrying a transition already applied returns the current parcel without adding
a duplicate history row. Every actual status change and initial creation writes
history atomically. Only managers can read full history.

Managers can correct parcel details before collection. Deleting a parcel returns
`204` and archives it: it disappears from ordinary reads, lists and public tracking,
and cannot be assigned or changed. Managers can still retrieve its history at
`/api/v1/parcels/{id}/history`. The migration adds `parcels.deleted_at` without
removing any existing records. Referenced clients, recipients, couriers and zones
cannot be physically deleted; this preserves referential integrity.

Lists support `page`, `page_size` (maximum 100), `sort_by` and `sort_order`.
Parcel lists combine `status`, `zone_id`, `destination_city`, `priority`, and `q`.
Sender, recipient and courier lists also support keyword search. Swagger lists
all accepted sorting fields and request schemas.

## Chatbot

Chat is disabled by default. Connect an existing OpenAI-compatible model endpoint
using the `CHATBOT_*` variables in `.env`, then restart the backend. For the optional
local vLLM service, set `VLLM_MODEL_PATH`, start it with
`docker compose --profile chatbot up -d vllm`, then enable chat.

Host Python uses `CHATBOT_BASE_URL`; the container uses
`CHATBOT_CONTAINER_BASE_URL`. HTTP is allowed only for `127.0.0.1` or the internal
`vllm` hostname with `CHATBOT_ALLOW_LOCAL_HTTP=true`; remote providers require HTTPS.
All authenticated roles can call `POST /api/v1/chatbot/messages` with
`{"message":"What does in transit mean?"}`. This endpoint gives general support;
it has no access to account or parcel records. Unauthenticated users use public
tracking. Provider failures return consistent `502`, `503`, or `504` errors.

## Tests and coverage

Unit tests mock service repositories. Integration tests run against PostgreSQL
and exercise real migrations, authentication and HTTP endpoints. The test database
must end in `_test`. Tests clear its application tables, so use the dedicated
stack below. Development data is never used by default.

```bash
conda activate smartlogi
export TEST_POSTGRES_PASSWORD=$(python -c 'import secrets; print(secrets.token_urlsafe(24))')
docker compose -p smartlogi-test -f compose.test.yml up -d --wait db-test
export TEST_DATABASE_URL="postgresql+psycopg://smartlogi_test:${TEST_POSTGRES_PASSWORD}@127.0.0.1:55432/smartlogi_test"
set -o pipefail
python -m pytest --cov=app --cov-report=term-missing --cov-report=html | tee validation/pytest-terminal.txt
python -m coverage report --include='app/modules/*/service.py' --fail-under=80 | tee validation/service-coverage.txt
```

The coverage gate applies to service modules as required. Open
`htmlcov/index.html` for the full HTML report. Without `TEST_DATABASE_URL`,
`python -m pytest tests/unit` runs offline and integration tests are skipped in a
full run. Tests disable the live chatbot and use a test-only JWT key.

To run the same tests entirely in Docker:

```bash
docker compose -p smartlogi-test -f compose.test.yml build tests
docker compose -p smartlogi-test -f compose.test.yml run --name smartlogi-test-results tests
docker cp smartlogi-test-results:/app/htmlcov ./htmlcov-container
docker rm smartlogi-test-results
docker compose -p smartlogi-test -f compose.test.yml down
```

The test database uses temporary storage and its own port/network. Stop the local
application before changing ports if they conflict. Validation results, the
terminal coverage report and a portable HTML archive are in `validation/`.

The `implementation/` documents describe earlier implementation stages. This
README and the running Swagger contract describe the current application.
