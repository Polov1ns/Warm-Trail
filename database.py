from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base

SQLALCHEMY_DATABASE_URL = "sqlite:///./warm_trail.db"
_configured_db_path = "./warm_trail.db"

engine = create_engine(
    SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False}
)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


def configure_database(db_path: str):
    global SQLALCHEMY_DATABASE_URL, SessionLocal, _configured_db_path, engine

    if db_path == _configured_db_path:
        return engine
    if db_path == ":memory:":
        database_url = "sqlite:///:memory:"
    else:
        path = Path(db_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        database_url = f"sqlite:///{path.as_posix()}"

    replacement_engine = create_engine(
        database_url,
        connect_args={"check_same_thread": False},
    )
    previous_engine = engine
    engine = replacement_engine
    SQLALCHEMY_DATABASE_URL = database_url
    _configured_db_path = db_path
    SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    previous_engine.dispose()
    return engine


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()