import hmac
import json
import time
from uuid import uuid4

import pytest
import sqlalchemy as sa
from fastapi.testclient import TestClient

from helm.api import Channel, build_app
from helm.modules.cases.infrastructure import metadata

workspace, connection = uuid4(), uuid4()
secret = b"a" * 32
message = {
    "external_id": "E1",
    "customer_ref": "C1",
    "thread_ref": "T1",
    "order_ref": "O-2048",
    "message": "Charged twice and missing shipment",
    "issues": ["payment", "delivery"],
}


@pytest.fixture
def engine():
    db = sa.create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=sa.pool.StaticPool
    )
    metadata.create_all(db)
    return db


@pytest.fixture
def client(engine):
    return TestClient(build_app(engine, {connection: Channel(workspace, secret)}))


def send(client, payload, key=secret, age=0):
    ts = str(int(time.time()) - age)
    raw = json.dumps(payload).encode()
    signature = hmac.digest(key, f"{connection}.{ts}.".encode() + raw, "sha256").hex()
    return client.post(
        f"/v1/hooks/{connection}",
        content=raw,
        headers={"X-Helm-Timestamp": ts, "X-Helm-Signature": signature},
    )


def test_signed_replay(client):
    assert client.get("/health").is_success and client.get("/ready").is_success
    first = send(client, message)
    assert first.status_code == 202
    assert send(client, message).json() == first.json()
    assert send(client, {**message, "message": "changed"}).status_code == 409


def test_reject_invalid(client):
    assert send(client, message, b"wrong").status_code == 401
    assert send(client, message, age=360).status_code == 401
    assert send(client, {**message, "workspace": "other"}).status_code == 422
    assert send(client, {**message, "issues": []}).status_code == 422
    assert send(client, {**message, "message": "a" * 66000}).status_code == 413
