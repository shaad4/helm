"""Case intake tables and fail-closed workspace policies."""

from alembic import op

revision = "0001"
down_revision = None
tables = (
    "customers",
    "members",
    "conversations",
    "messages",
    "cases",
    "audit",
    "issues",
    "outbox",
)

DDL = """CREATE TABLE customers (
	workspace_id UUID NOT NULL,
	id UUID NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	merchant_ref TEXT NOT NULL,
	PRIMARY KEY (workspace_id, id),
	UNIQUE (workspace_id, merchant_ref)
);
CREATE TABLE members (
	workspace_id UUID NOT NULL,
	id UUID NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	issuer TEXT NOT NULL,
	subject TEXT NOT NULL,
	role TEXT NOT NULL,
	PRIMARY KEY (workspace_id, id),
	UNIQUE (workspace_id, issuer, subject)
);
CREATE TABLE conversations (
	workspace_id UUID NOT NULL,
	id UUID NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	customer_id UUID NOT NULL,
	connection_id UUID NOT NULL,
	thread_ref TEXT NOT NULL,
	PRIMARY KEY (workspace_id, id),
	FOREIGN KEY(workspace_id, customer_id) REFERENCES customers (workspace_id, id),
	UNIQUE (workspace_id, connection_id, thread_ref)
);
CREATE TABLE messages (
	workspace_id UUID NOT NULL,
	id UUID NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	connection_id UUID NOT NULL,
	conversation_id UUID NOT NULL,
	external_id TEXT NOT NULL,
	digest TEXT NOT NULL,
	body TEXT NOT NULL,
	PRIMARY KEY (workspace_id, id),
	FOREIGN KEY(workspace_id, conversation_id) REFERENCES conversations (workspace_id, id),
	UNIQUE (workspace_id, connection_id, external_id)
);
CREATE TABLE cases (
	workspace_id UUID NOT NULL,
	id UUID NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	message_id UUID NOT NULL,
	order_ref TEXT NOT NULL,
	status TEXT NOT NULL,
	PRIMARY KEY (workspace_id, id),
	FOREIGN KEY(workspace_id, message_id) REFERENCES messages (workspace_id, id),
	UNIQUE (workspace_id, message_id)
);
CREATE TABLE audit (
	workspace_id UUID NOT NULL,
	id UUID NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	actor TEXT NOT NULL,
	event TEXT NOT NULL,
	case_id UUID NOT NULL,
	PRIMARY KEY (workspace_id, id),
	FOREIGN KEY(workspace_id, case_id) REFERENCES cases (workspace_id, id)
);
CREATE TABLE issues (
	workspace_id UUID NOT NULL,
	id UUID NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	case_id UUID NOT NULL,
	kind TEXT NOT NULL,
	state TEXT NOT NULL,
	PRIMARY KEY (workspace_id, id),
	FOREIGN KEY(workspace_id, case_id) REFERENCES cases (workspace_id, id),
	UNIQUE (workspace_id, case_id, kind)
);
CREATE TABLE outbox (
	workspace_id UUID NOT NULL,
	id UUID NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	case_id UUID NOT NULL,
	topic TEXT NOT NULL,
	published_at TIMESTAMP WITH TIME ZONE,
	PRIMARY KEY (workspace_id, id),
	FOREIGN KEY(workspace_id, case_id) REFERENCES cases (workspace_id, id)
);"""


def upgrade() -> None:
    for statement in DDL.split(";"):
        if statement.strip():
            op.execute(statement.strip())
    for table in tables:
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
        match = "workspace_id = CAST(NULLIF(current_setting('helm.tenant', true), '') AS uuid)"
        op.execute(
            f"CREATE POLICY tenant_scope ON {table} USING ({match}) WITH CHECK ({match})"
        )


def downgrade() -> None:
    for table in reversed(tables):
        op.drop_table(table)
