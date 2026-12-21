"""Run against a migrated disposable database with MIGRATION_URL set."""

import os
from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

import pytest
import sqlalchemy as sa

from helm.modules.cases.application import Inbound
from helm.modules.cases.infrastructure import ingest, issues, outbox


@pytest.mark.skipif("HELM_TEST_DSN" not in os.environ, reason="requires disposable Postgres")
def test_concurrent_redelivery():
    db = sa.create_engine(os.environ["MIGRATION_URL"])
    workspace, channel = uuid4(), uuid4()
    event = Inbound("msg", "test", "thread", "order", "test", ("delivery", "payment"))
    with ThreadPoolExecutor(max_workers=4) as pool:
        ids = {
            r.id for r in pool.map(lambda _: ingest(db, workspace, channel, event), range(8))
        }
    assert len(ids) == 1
    with db.connect() as conn:
        for table, expected in [(issues, 2), (outbox, 1)]:
            assert (
                conn.scalar(
                    sa.select(sa.func.count())
                    .select_from(table)
                    .where(table.c.workspace_id == workspace)
                )
                == expected
            )
    db.dispose()
