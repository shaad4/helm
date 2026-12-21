"""A single database transaction owns message deduplication, case creation and outbox."""

import hashlib
import json
from dataclasses import asdict
from typing import Any
from uuid import UUID, uuid4

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.engine import Connection, Engine

from .application import Conflict, Inbound, Receipt

metadata = sa.MetaData()


def scoped(name: str, *columns: Any) -> sa.Table:
    return sa.Table(
        name,
        metadata,
        sa.Column("workspace_id", sa.Uuid, primary_key=True),
        sa.Column("id", sa.Uuid, primary_key=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        *columns,
    )


def field(name: str) -> sa.Column[str]:
    return sa.Column(name, sa.Text, nullable=False)


def link(name: str, target: str) -> sa.ForeignKeyConstraint:
    return sa.ForeignKeyConstraint(
        ["workspace_id", name], [target + ".workspace_id", target + ".id"]
    )


members = scoped(
    "members",
    field("issuer"),
    field("subject"),
    field("role"),
    sa.UniqueConstraint("workspace_id", "issuer", "subject"),
)
customers = scoped(
    "customers", field("merchant_ref"), sa.UniqueConstraint("workspace_id", "merchant_ref")
)
conversations = scoped(
    "conversations",
    sa.Column("customer_id", sa.Uuid, nullable=False),
    sa.Column("connection_id", sa.Uuid, nullable=False),
    field("thread_ref"),
    link("customer_id", "customers"),
    sa.UniqueConstraint("workspace_id", "connection_id", "thread_ref"),
)
messages = scoped(
    "messages",
    sa.Column("connection_id", sa.Uuid, nullable=False),
    sa.Column("conversation_id", sa.Uuid, nullable=False),
    link("conversation_id", "conversations"),
    field("external_id"),
    field("digest"),
    field("body"),
    sa.UniqueConstraint("workspace_id", "connection_id", "external_id"),
)
cases = scoped(
    "cases",
    sa.Column("message_id", sa.Uuid, nullable=False),
    link("message_id", "messages"),
    field("order_ref"),
    field("status"),
    sa.UniqueConstraint("workspace_id", "message_id"),
)
issues = scoped(
    "issues",
    sa.Column("case_id", sa.Uuid, nullable=False),
    link("case_id", "cases"),
    field("kind"),
    field("state"),
    sa.UniqueConstraint("workspace_id", "case_id", "kind"),
)
outbox = scoped(
    "outbox",
    sa.Column("case_id", sa.Uuid, nullable=False),
    link("case_id", "cases"),
    field("topic"),
    sa.Column("published_at", sa.DateTime(timezone=True)),
)
audit = scoped(
    "audit",
    field("actor"),
    field("event"),
    sa.Column("case_id", sa.Uuid, nullable=False),
    link("case_id", "cases"),
)


def tenant(conn: Connection, workspace: UUID) -> None:
    if conn.dialect.name == "postgresql":
        conn.execute(
            sa.text("SELECT set_config('helm.tenant', :tenant, true)"),
            {"tenant": str(workspace)},
        )


def find_or_add(conn: Connection, table: sa.Table, keys: dict[str, Any], **extra: Any) -> UUID:
    insert = pg_insert if conn.dialect.name == "postgresql" else sqlite_insert
    query = (
        insert(table)
        .values(**keys, **extra, id=uuid4())
        .on_conflict_do_nothing(index_elements=list(keys))
    )
    conn.execute(query)
    return UUID(str(conn.execute(sa.select(table.c.id).filter_by(**keys)).scalar_one()))


def ingest(engine: Engine, workspace: UUID, connection: UUID, event: Inbound) -> Receipt:
    digest = hashlib.sha256(json.dumps(asdict(event), sort_keys=True).encode()).hexdigest()
    with engine.begin() as conn:
        tenant(conn, workspace)
        customer = find_or_add(
            conn, customers, {"workspace_id": workspace, "merchant_ref": event.customer_ref}
        )
        thread = find_or_add(
            conn,
            conversations,
            {
                "workspace_id": workspace,
                "connection_id": connection,
                "thread_ref": event.thread_ref,
            },
            customer_id=customer,
        )
        if (
            conn.scalar(
                sa.select(conversations.c.customer_id).filter_by(
                    workspace_id=workspace, id=thread
                )
            )
            != customer
        ):
            raise Conflict
        message = find_or_add(
            conn,
            messages,
            {
                "workspace_id": workspace,
                "connection_id": connection,
                "external_id": event.external_id,
            },
            conversation_id=thread,
            digest=digest,
            body=event.message,
        )
        if (
            conn.scalar(
                sa.select(messages.c.digest).filter_by(workspace_id=workspace, id=message)
            )
            != digest
        ):
            raise Conflict
        existing = conn.scalar(
            sa.select(cases.c.id).filter_by(workspace_id=workspace, message_id=message)
        )
        if existing:
            return Receipt(existing)
        case = uuid4()
        conn.execute(
            cases.insert().values(
                workspace_id=workspace,
                id=case,
                message_id=message,
                order_ref=event.order_ref,
                status="new",
            )
        )
        for kind in sorted(set(event.issues)):
            conn.execute(
                issues.insert().values(
                    workspace_id=workspace, id=uuid4(), case_id=case, kind=kind, state="open"
                )
            )
        conn.execute(
            outbox.insert().values(
                workspace_id=workspace, id=uuid4(), case_id=case, topic="case.created.v1"
            )
        )
        conn.execute(
            audit.insert().values(
                workspace_id=workspace,
                id=uuid4(),
                case_id=case,
                actor=str(connection),
                event="case.created",
            )
        )
        return Receipt(case)


def case_detail(
    engine: Engine, workspace: UUID, case_id: UUID, issuer: str, subject: str
) -> dict[str, Any] | None:
    with engine.begin() as conn:
        tenant(conn, workspace)
        role = conn.scalar(
            sa.select(members.c.role).filter_by(
                workspace_id=workspace, issuer=issuer, subject=subject
            )
        )
        if role not in {"operator", "supervisor"}:
            raise PermissionError
        statement = (
            sa.select(cases.c.id, cases.c.status, cases.c.order_ref, messages.c.body)
            .select_from(cases.join(messages))
            .where(cases.c.workspace_id == workspace, cases.c.id == case_id)
        )
        case = conn.execute(statement).mappings().one_or_none()
        if case is None:
            return None
        query = (
            sa.select(issues.c.kind, issues.c.state)
            .where(issues.c.workspace_id == workspace, issues.c.case_id == case_id)
            .order_by(issues.c.kind)
        )
        return {**case, "issues": [dict(row) for row in conn.execute(query).mappings()]}
