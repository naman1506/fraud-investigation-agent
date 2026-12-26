from alembic import context
from app.db.session import engine
from app.models.entities import Base


def include_name(name, kind, parents):
    # LangGraph owns its own PostgreSQL checkpoint migrations in the same schema.
    return kind != "table" or name in Base.metadata.tables


with engine.connect() as connection:
    context.configure(
        connection=connection,
        target_metadata=Base.metadata,
        render_as_batch=True,
        include_name=include_name,
    )
    with context.begin_transaction():
        context.run_migrations()
