
import pytest

from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.db_models import Base
from app.document_loader import load_synthetic_dataset
from app.seed_database import MANIFEST_PATH, seed_dataset


@pytest.fixture
def database_engine():
    engine = create_engine(
        "sqlite+pysqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    @event.listens_for(engine, "connect")
    def enable_foreign_keys(dbapi_connection, connection_record):
        dbapi_connection.execute("PRAGMA foreign_keys=ON")

    Base.metadata.create_all(engine)

    try:
        yield engine

    finally:
        engine.dispose()


@pytest.fixture
def seeded_engine(database_engine):
    dataset = load_synthetic_dataset(MANIFEST_PATH)

    with Session(database_engine) as session:
        with session.begin():
            seed_dataset(session, dataset)

    return database_engine
