from sqlalchemy import create_mock_engine

from app.models import Base


def test_schema_compiles_for_postgres_with_precise_money_and_scoped_relations():
    statements = []
    engine = create_mock_engine(
        "postgresql+psycopg://",
        lambda sql, *a, **k: statements.append(str(sql.compile(dialect=engine.dialect))),
    )
    Base.metadata.create_all(engine)
    ddl = "\n".join(statements)
    assert "NUMERIC(14, 2)" in ddl
    assert "FOREIGN KEY(household_id, staff_id)" in ddl
    assert "UNIQUE (household_id, subcategory_id, period)" in ddl
    assert "action_receipts" in Base.metadata.tables
    assert len(Base.metadata.tables) == 21
