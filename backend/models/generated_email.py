"""
GeneratedEmail Model - ORM representation of AI-generated emails.

Fields match the PLAN.md 'generated_emails' table specification:
id, recruiter_id, subject, body, status, created_at

Status values: pending, approved, sent, failed, skipped
"""

import enum

from sqlalchemy import Column, Enum, ForeignKey, Integer, String, Text
from sqlalchemy.orm import relationship

from backend.models.base import Base, TimestampMixin


class EmailStatus(str, enum.Enum):
    """
    Allowed status values for generated emails.

    Inherits from str so the enum value serializes cleanly to JSON.

    Workflow:
        Generated → pending
        User approves → approved
        User skips → skipped
        Send succeeds → sent
        Send fails → failed
    """

    PENDING = "pending"
    APPROVED = "approved"
    SENT = "sent"
    FAILED = "failed"
    SKIPPED = "skipped"


class GeneratedEmail(Base, TimestampMixin):
    """
    Represents an AI-generated email for a specific recruiter.

    Attributes:
        id: Primary key.
        recruiter_id: Foreign key to the recruiters table.
        subject: Email subject line.
        body: Email body text.
        status: Current workflow status (pending → approved → sent).
        created_at: Timestamp when the record was created (from TimestampMixin).
        recruiter: Relationship back to the Recruiter model.
        email_logs: Relationship to send attempt logs.
    """

    __tablename__ = "generated_emails"

    id: int = Column(Integer, primary_key=True, autoincrement=True)
    recruiter_id: int = Column(
        Integer,
        ForeignKey("recruiters.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    subject: str = Column(String(500), nullable=False)
    body: str = Column(Text, nullable=False)
    status: str = Column(
        Enum(EmailStatus),
        default=EmailStatus.PENDING,
        nullable=False,
        index=True,
    )

    # Relationships
    recruiter = relationship("Recruiter", back_populates="generated_emails")
    email_logs = relationship(
        "EmailLog",
        back_populates="generated_email",
        cascade="all, delete-orphan",
    )

    def __repr__(self) -> str:
        return (
            f"<GeneratedEmail(id={self.id}, recruiter_id={self.recruiter_id}, "
            f"status='{self.status}')>"
        )
