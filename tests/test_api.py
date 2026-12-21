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


def test_authenticated_case_read(engine):
    import jwt
    from cryptography.hazmat.primitives.asymmetric import rsa
    from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

    from helm.auth import AccessVerifier
    from helm.modules.cases.infrastructure import members

    private = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    public = (
        private.public_key()
        .public_bytes(Encoding.PEM, PublicFormat.SubjectPublicKeyInfo)
        .decode()
    )
    verifier = AccessVerifier("https://issuer.example", "helm", public)
    app = TestClient(build_app(engine, {connection: Channel(workspace, secret)}, verifier))
    case = send(app, message).json()["id"]
    second = uuid4()
    with engine.begin() as conn:
        for tenant, role, sub in [
            (workspace, "operator", "op"),
            (second, "operator", "op"),
            (workspace, "analyst", "analyst"),
        ]:
            conn.execute(
                members.insert().values(
                    id=uuid4(),
                    workspace_id=tenant,
                    issuer=verifier.issuer,
                    subject=sub,
                    role=role,
                )
            )

    def read(tenant=workspace, typ="at+jwt", **overrides):
        now = int(time.time())
        claims = {
            "iss": verifier.issuer,
            "aud": "helm",
            "exp": now + 60,
            "iat": now,
            "sub": "op",
            **overrides,
        }
        token = jwt.encode(claims, private, algorithm="RS256", headers={"typ": typ})
        return app.get(
            f"/v1/workspaces/{tenant}/cases/{case}",
            headers={"Authorization": "Bearer " + token},
        )

    assert read().json()["issues"] == [
        {"kind": "delivery", "state": "open"},
        {"kind": "payment", "state": "open"},
    ]
    assert read(second).status_code == 404
    assert read(sub="analyst").status_code == 403
    assert read(iss="other").status_code == 401
    assert read(exp=0).status_code == 401
    assert read(aud="other").status_code == 401
    assert read(typ="JWT").status_code == 401
