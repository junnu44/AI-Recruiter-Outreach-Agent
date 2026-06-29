"""
Models Package - SQLAlchemy ORM models and Pydantic schemas.

Exports all models for convenient imports:
    from backend.models import Recruiter, GeneratedEmail, EmailStatus
"""

from backend.models.base import Base, TimestampMixin
from backend.models.recruiter import Recruiter
from backend.models.resume_profile import ResumeProfile
from backend.models.generated_email import GeneratedEmail, EmailStatus
from backend.models.email_log import EmailLog

__all__ = [
    "Base",
    "TimestampMixin",
    "Recruiter",
    "ResumeProfile",
    "GeneratedEmail",
    "EmailStatus",
    "EmailLog",
]
