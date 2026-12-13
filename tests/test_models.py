"""models.py must describe the same tables as the real database (made by db/schema.sql)."""
from sqlalchemy import inspect

from backend.app.models import Base


def simple_type(t, dialect) -> str:
    """The type as PostgreSQL writes it: 'TEXT', 'DOUBLE PRECISION', 'REAL', 'JSONB'..."""
    return t.compile(dialect).upper()


def test_every_model_matches_its_table(app):
    from backend.app.database import engine
    db = inspect(engine())
    for table in Base.metadata.sorted_tables:
        real = {c["name"]: c for c in db.get_columns(table.name)}
        assert real, f"table {table.name} is missing in the database"
        assert list(real) == [c.name for c in table.columns], f"{table.name}: columns differ"
        for column in table.columns:
            db_column = real[column.name]
            dialect = engine().dialect
            assert simple_type(db_column["type"], dialect) == simple_type(column.type, dialect), \
                f"{table.name}.{column.name}: type differs"
            assert db_column["nullable"] == column.nullable, f"{table.name}.{column.name}: nullable differs"
