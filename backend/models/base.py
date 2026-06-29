"""
SQLAlchemy Base - Declarative base class and common mixins.

All ORM models inherit from Base. The TimestampMixin adds
automatic created_at tracking to any model that uses it.
"""

from datetime import datetime

from sqlalchemy import Column, DateTime, Integer
from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    """
    Declarative base class for all SQLAlchemy ORM models.

    Provides a shared metadata registry so all models are
    discovered automatically during table creation.
    """
    pass


class TimestampMixin:
    """
    Mixin that adds a created_at column with automatic timestamping.

    Usage:
        class MyModel(Base, TimestampMixin):
            __tablename__ = "my_table"
            id = Column(Integer, primary_key=True)
    """

    created_at = Column(
        DateTime,
        default=datetime.utcnow,
        nullable=False,
        doc="Timestamp when the record was created (UTC).",
    )
