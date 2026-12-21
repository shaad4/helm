import os

import sqlalchemy as sa
from alembic import context

from helm.modules.cases.infrastructure import metadata

if context.is_offline_mode():
    context.configure(url="postgresql+psycopg://", literal_binds=True, target_metadata=metadata)
    with context.begin_transaction():
        context.run_migrations()
else:
    engine = sa.create_engine(os.environ["MIGRATION_URL"])
    with engine.connect() as conn:
        context.configure(connection=conn, target_metadata=metadata)
        with context.begin_transaction():
            context.run_migrations()
