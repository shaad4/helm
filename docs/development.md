# Development guide

Use Python 3.12 and uv from the repository root. All examples use synthetic data.

## Offline checks

```sh
uv sync --locked
PYTHONPATH=src uv run python -m helm.demo
PYTHONPATH=src uv run python -m helm.scenarios --seed 42
uv run ruff format --check src tests migrations
uv run ruff check src tests migrations
uv run mypy src
uv run pytest -q
```

The scenario generator writes 80 development and 40 reserved variants under the ignored .local/scenarios directory. They share eight scenario families and are useful for regression checks. They cannot establish generalization to unseen customer requests.

The fixture adapter loads the order and transaction snapshot. The investigation checks workspace, customer, order and shipment ownership before inspecting payments. Events must arrive in capture order. A repeated event ID with different details is invalid. Two full captures warrant review, while a prior pending or settled refund stops another proposal. No funds move.

## API and storage

Use a fresh PostgreSQL 16 test database. The initial Alembic migration creates eight intake tables in the default schema. Do not combine this migration with the broader design draft. Supply the following variables through the process environment.

| Variable | Purpose |
| --- | --- |
| MIGRATION_URL | SQLAlchemy postgresql+psycopg URL with migration privileges |
| DATABASE_URL | Restricted application role using the same database and driver |
| WORKSPACE_ID and CONNECTION_ID | UUIDs for the configured synthetic channel |
| WEBHOOK_SECRET | Separate random secret of at least 32 bytes |
| OIDC_ISSUER and OIDC_AUDIENCE | Exact issuer and intended API audience |
| OIDC_PUBLIC_KEY_FILE | Path to the trusted RSA public key in PEM format |

```sh
uv run alembic upgrade head
PYTHONPATH=src uv run uvicorn helm.api:create_app --factory
```

Grant the runtime role schema usage, SELECT on members, and SELECT and INSERT on the remaining intake tables. It must have no superuser or BYPASSRLS privileges. An administrator provisions a members row with workspace_id, a unique id, issuer, subject and role (operator or supervisor) under the correct transaction-local helm.tenant setting. The API validates signed RS256 access tokens with type at+jwt using a pinned public key. Browser sign-in, automatic key rotation and a membership UI are outside this slice.

- GET /health checks liveness. GET /ready checks that the cases table is accessible.
- POST /v1/hooks/{connection_id} accepts the signed JSON below and returns a case ID. Repeat the identical message to reuse the original receipt. Changing the body under the same external ID returns 409.
- GET /v1/workspaces/{workspace_id}/cases/{case_id} requires a bearer access token and matching staff membership. It returns the submitted case and issue states.

```json
{
  "external_id": "event-1",
  "customer_ref": "C1",
  "thread_ref": "thread-1",
  "order_ref": "O-2048",
  "message": "Charged twice and missing shipment",
  "issues": ["payment", "delivery"]
}
```

Send X-Helm-Timestamp as Unix seconds. X-Helm-Signature is the lowercase hexadecimal HMAC-SHA256 of the canonical connection UUID, a dot, the timestamp, another dot and the exact raw body bytes. See [the API tests](../tests/test_api.py) for a working client. The trusted adapter supplies issue labels. Customer references alone are insufficient proof of ownership. Message bodies are stored as plain text in this test implementation.

## PostgreSQL integration checks

Use a disposable test database only. Set HELM_TEST_DSN to the equivalent plain PostgreSQL connection URI for psql and MIGRATION_URL to the same database. The SQL test creates a temporary restricted role inside a rolled-back transaction. The concurrent replay test inserts synthetic records.

```sh
uv run alembic upgrade head
psql -X -v ON_ERROR_STOP=1 "$HELM_TEST_DSN" -f tests/isolation.sql
uv run pytest -q tests/test_postgres.py
```

A successful intake writes the customer, thread, message, case, issues, audit record and outbox entry atomically. The outbox remains pending until a dispatcher is implemented.
