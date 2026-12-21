"""Composition root for the Phase 1 synthetic support service."""

import hmac
import os
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Literal
from uuid import UUID

import jwt
import sqlalchemy as sa
from fastapi import FastAPI, Header, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from starlette.concurrency import run_in_threadpool

from helm.auth import AccessVerifier
from helm.modules.cases.application import Conflict, Inbound, Receipt
from helm.modules.cases.infrastructure import case_detail, cases, ingest


@dataclass(frozen=True)
class Channel:
    workspace: UUID
    secret: bytes

    def __post_init__(self) -> None:
        if len(self.secret) < 32:
            raise ValueError("Use a channel secret of at least 32 bytes")


class Message(BaseModel):
    model_config = ConfigDict(
        extra="forbid", str_strip_whitespace=True, str_min_length=1, str_max_length=4096
    )
    external_id: str
    customer_ref: str
    thread_ref: str
    order_ref: str
    message: str
    issues: tuple[Literal["payment", "delivery"], ...] = Field(min_length=1, max_length=2)

    def to_event(self) -> Inbound:
        return Inbound(**self.model_dump())


def build_app(
    engine: sa.Engine, channels: dict[UUID, Channel], verifier: AccessVerifier | None = None
) -> FastAPI:
    app = FastAPI(title="Helm | Phase 1")

    @app.get("/health")
    def health() -> dict[str, bool]:
        return {"alive": True}

    @app.get("/ready")
    def ready() -> dict[str, bool]:
        try:
            with engine.connect() as conn:
                conn.execute(sa.select(cases.c.id).limit(0))
        except sa.exc.SQLAlchemyError:
            raise HTTPException(503, "Storage unavailable") from None
        return {"ready": True}

    @app.post("/v1/hooks/{connection_id}", status_code=202)
    async def receive(
        connection_id: UUID,
        request: Request,
        x_helm_timestamp: str = Header(),
        x_helm_signature: str = Header(),
    ) -> Receipt:
        channel = channels.get(connection_id)
        if (
            not channel
            or not x_helm_timestamp.isascii()
            or not x_helm_timestamp.isdecimal()
            or len(x_helm_timestamp) > 12
            or abs(time.time() - int(x_helm_timestamp)) > 300
        ):
            raise HTTPException(401, "Invalid signature or timestamp")
        raw = bytearray()
        async for chunk in request.stream():
            if len(raw) + len(chunk) > 65536:
                raise HTTPException(413, "Message too large")
            raw.extend(chunk)
        signed = f"{connection_id}.{x_helm_timestamp}.".encode() + raw
        signature = hmac.digest(channel.secret, signed, "sha256").hex()
        if not hmac.compare_digest(signature.encode(), x_helm_signature.encode()):
            raise HTTPException(401, "Invalid signature or timestamp")
        try:
            event = Message.model_validate_json(raw).to_event()
        except ValidationError:
            raise HTTPException(422, "Invalid support message") from None
        try:
            return await run_in_threadpool(
                ingest, engine, channel.workspace, connection_id, event
            )
        except Conflict:
            raise HTTPException(409, "Conflicting message or customer identity") from None

    @app.get("/v1/workspaces/{workspace_id}/cases/{case_id}")
    def read_case(
        workspace_id: UUID, case_id: UUID, authorization: str = Header(default="")
    ) -> dict[str, object]:
        scheme, _, token = authorization.partition(" ")
        if verifier is None or scheme.lower() != "bearer" or not token:
            raise HTTPException(401, "Bearer access token required")
        try:
            subject = verifier.subject(token)
        except jwt.InvalidTokenError:
            raise HTTPException(401, "Invalid access token") from None
        try:
            result = case_detail(engine, workspace_id, case_id, verifier.issuer, subject)
        except PermissionError:
            raise HTTPException(403, "Operator role required") from None
        if result is None:
            raise HTTPException(404, "Case not found")
        return result

    return app


def create_app() -> FastAPI:
    engine = sa.create_engine(
        os.environ["DATABASE_URL"], pool_pre_ping=True, hide_parameters=True
    )
    channel = Channel(UUID(os.environ["WORKSPACE_ID"]), os.environ["WEBHOOK_SECRET"].encode())
    verifier = AccessVerifier(
        os.environ["OIDC_ISSUER"],
        os.environ["OIDC_AUDIENCE"],
        Path(os.environ["OIDC_PUBLIC_KEY_FILE"]).read_text(),
    )
    return build_app(engine, {UUID(os.environ["CONNECTION_ID"]): channel}, verifier)
