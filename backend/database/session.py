"""
Database Session Management - Engine creation and session factory.

Provides:
- get_engine(): Creates or returns the SQLAlchemy engine singleton.
- get_session_factory(): Returns a configured sessionmaker.
- get_db_session(): Context manager for safe transaction handling.

Database logic is kept separate from business logic (Rule 8).
"""

from contextlib import contextmanager
from typing import Generator

from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from backend.config.settings import settings
from backend.utils.logger import get_logger

logger = get_logger(__name__)

# Module-level singletons (initialized lazily)
_engine: Engine | None = None
_session_factory: sessionmaker | None = None


def get_engine() -> Engine:
    """
    Create or return the SQLAlchemy engine singleton.

    Uses the DATABASE_URL from settings. For SQLite, enables
    check_same_thread=False to allow multi-threaded access
    (required by Streamlit's threading model).

    Returns:
        The SQLAlchemy Engine instance.
    """
    global _engine
    if _engine is None:
        connect_args = {}
        if settings.DATABASE_URL.startswith("sqlite"):
            connect_args["check_same_thread"] = False

        _engine = create_engine(
            settings.DATABASE_URL,
            echo=settings.APP_DEBUG,
            connect_args=connect_args,
            pool_pre_ping=True,
        )
        logger.info("Database engine created — url=%s", settings.DATABASE_URL)
    return _engine


def get_session_factory() -> sessionmaker:
    """
    Create or return the session factory singleton.

    Returns:
        A configured sessionmaker bound to the engine.
    """
    global _session_factory
    if _session_factory is None:
        engine = get_engine()
        _session_factory = sessionmaker(
            bind=engine,
            autocommit=False,
            autoflush=False,
            expire_on_commit=False,
        )
        logger.info("Session factory created.")
    return _session_factory


@contextmanager
def get_db_session() -> Generator[Session, None, None]:
    """
    Context manager that provides a transactional database session.

    Commits on successful exit, rolls back on exception,
    and always closes the session.

    Usage:
        with get_db_session() as session:
            session.add(my_model)
            # auto-committed on exit

    Yields:
        A SQLAlchemy Session instance.
    """
    factory = get_session_factory()
    session: Session = factory()
    try:
        yield session
        session.commit()
        logger.debug("Session committed successfully.")
    except Exception as exc:
        session.rollback()
        logger.error("Session rolled back due to error: %s", exc)
        raise
    finally:
        session.close()


def reset_engine() -> None:
    """
    Reset the engine and session factory singletons.

    Used primarily in testing to swap in an in-memory database.
    """
    global _engine, _session_factory
    if _engine is not None:
        _engine.dispose()
    _engine = None
    _session_factory = None
    logger.info("Database engine and session factory reset.")
