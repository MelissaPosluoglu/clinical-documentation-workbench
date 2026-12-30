
import os
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import URL, create_engine
from sqlalchemy.engine import make_url


ENV_PATH = Path(__file__).resolve().parents[2] / ".env"


def get_database_url() -> URL:
    load_dotenv(ENV_PATH)

    database_url = os.getenv("DATABASE_URL")

    if database_url:
        return make_url(database_url)

    password = os.getenv("POSTGRES_PASSWORD")

    if not password:
        raise RuntimeError("Database credentials are missing.")

    return URL.create(
        drivername="postgresql+psycopg",
        username="clinical_admin",
        password=password,
        host=os.getenv("CLINICAL_DB_HOST", "127.0.0.1"),
        port=int(os.getenv("CLINICAL_DB_PORT", "5433")),
        database="clinical_workbench",
    )


def create_database_engine():
    return create_engine(
        get_database_url(),
        pool_pre_ping=True,
    )
