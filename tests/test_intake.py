from dataclasses import replace
from uuid import uuid4

import pytest
import sqlalchemy as sa

from helm.modules.cases.application import Conflict, Inbound
from helm.modules.cases.infrastructure import ingest, metadata

event = Inbound("E", "C", "T", "O", "Missing order, charged twice", ("payment", "delivery"))
workspace, channel = uuid4(), uuid4()


@pytest.fixture
def engine():
    db = sa.create_engine("sqlite://")
    metadata.create_all(db)
    return db


def counts(engine):
    with engine.connect() as conn:
        return {
            t.name: conn.scalar(sa.select(sa.func.count()).select_from(t))
            for t in metadata.tables.values()
        }


def test_idempotent(engine):
    original = ingest(engine, workspace, channel, event)
    assert ingest(engine, workspace, channel, event) == original
    assert counts(engine) == {
        "customers": 1,
        "conversations": 1,
        "messages": 1,
        "cases": 1,
        "issues": 2,
        "outbox": 1,
        "audit": 1,
        "members": 0,
    }


@pytest.mark.parametrize(
    "change", [{"message": "changed"}, {"customer_ref": "other", "external_id": "new"}]
)
def test_conflict_rolls_back(engine, change):
    ingest(engine, workspace, channel, event)
    before = counts(engine)
    with pytest.raises(Conflict):
        ingest(engine, workspace, channel, replace(event, **change))
    assert counts(engine) == before


def test_outbox_failure_rolls_back_case(engine):
    with engine.begin() as conn:
        conn.exec_driver_sql(
            "CREATE TRIGGER fail BEFORE INSERT ON outbox BEGIN SELECT RAISE(ABORT,'test'); END"
        )
    with pytest.raises(sa.exc.IntegrityError):
        ingest(engine, workspace, channel, event)
    assert not any(counts(engine).values())
