from collections.abc import Generator

from sqlalchemy import create_engine, event
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from config import get_settings

URL = get_settings().sqlalchemy_url
IS_POSTGRES = URL.startswith("postgresql")

if IS_POSTGRES:
    # prepare_threshold=None keeps psycopg compatible with pooled (pgbouncer) endpoints.
    engine = create_engine(
        URL, pool_pre_ping=True, pool_size=5, max_overflow=10, pool_recycle=300, connect_args={"prepare_threshold": None}
    )
else:
    engine = create_engine(URL, connect_args={"check_same_thread": False})

    @event.listens_for(engine, "connect")
    def _enable_foreign_keys(connection, _record) -> None:
        connection.execute("PRAGMA foreign_keys=ON")

SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


def get_db() -> Generator[Session, None, None]:
    with SessionLocal() as db:
        yield db
