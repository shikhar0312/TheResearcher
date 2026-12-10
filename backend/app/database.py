import os
from pathlib import Path

from dotenv import dotenv_values
from sqlalchemy import URL, create_engine

LOCAL_ENV = Path(__file__).resolve().parents[2] / ".env"


def database_url() -> str | URL:
    if url := os.getenv("DATABASE_URL"):
        return url
    password = os.getenv("POSTGRES_PASSWORD") or dotenv_values(LOCAL_ENV).get("POSTGRES_PASSWORD")
    return URL.create(
        "postgresql+psycopg", username="researcher", password=password,
        host="127.0.0.1", port=55432, database="researcher",
    )


engine = create_engine(database_url(), hide_parameters=True, pool_pre_ping=True, connect_args={"connect_timeout": 5})
