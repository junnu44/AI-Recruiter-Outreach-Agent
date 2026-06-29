"""
Database Initialization - Creates all tables defined by ORM models.

Run this module directly to initialize the database:
    python -m backend.database.init_db

Or call init_database() from application startup code.
"""

from backend.database.session import get_engine
from backend.models.base import Base
from backend.utils.logger import get_logger

# Import all models so they register with Base.metadata.
# These imports are required even though they appear unused.
from backend.models.recruiter import Recruiter  # noqa: F401
from backend.models.resume_profile import ResumeProfile  # noqa: F401
from backend.models.generated_email import GeneratedEmail  # noqa: F401
from backend.models.email_log import EmailLog  # noqa: F401

logger = get_logger(__name__)


def init_database() -> None:
    """
    Create all database tables.

    Uses Base.metadata.create_all() which is idempotent — safe to
    call multiple times. Existing tables are not modified.

    Raises:
        SQLAlchemy exceptions if the database connection fails.
    """
    try:
        engine = get_engine()
        Base.metadata.create_all(bind=engine)
        logger.info(
            "Database initialized successfully. Tables: %s",
            list(Base.metadata.tables.keys()),
        )
    except Exception as exc:
        logger.error("Failed to initialize database: %s", exc)
        raise


def drop_all_tables() -> None:
    """
    Drop all database tables.

    WARNING: This is destructive and should only be used in
    development/testing environments.
    """
    try:
        engine = get_engine()
        Base.metadata.drop_all(bind=engine)
        logger.warning("All database tables dropped.")
    except Exception as exc:
        logger.error("Failed to drop database tables: %s", exc)
        raise


if __name__ == "__main__":
    print("Initializing database...")
    init_database()
    print("Database initialized successfully.")
