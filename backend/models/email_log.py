"""
EmailLog Model - ORM representation of email send attempt logs.

Fields match the PLAN.md 'email_logs' table specification:
id, generated_email_id, recipient, sent_time, provider, response, status
"""

from sqlalchemy import Column, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import relationship

from backend.models.base import Base


class EmailLog(Base):
    """
    Records each email send attempt for auditing and tracking.

    Attributes:
        id: Primary key.
        generated_email_id: Foreign key to the generated_emails table.
        recipient: Email address the email was sent to.
        sent_time: Timestamp when the send attempt occurred.
        provider: Email provider used (gmail, outlook).
        response: Raw response or error message from the provider.
        status: Result of the send attempt (sent, failed).
        generated_email: Relationship back to the GeneratedEmail model.
    """

    __tablename__ = "email_logs"

    id: int = Column(Integer, primary_key=True, autoincrement=True)
    generated_email_id: int = Column(
        Integer,
        ForeignKey("generated_emails.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    recipient: str = Column(String(255), nullable=False)
    sent_time: str = Column(DateTime, nullable=True)
    provider: str = Column(String(50), nullable=True, doc="Email provider: gmail or outlook.")
    response: str = Column(Text, nullable=True, doc="Raw API response or error message.")
    status: str = Column(String(50), nullable=True, doc="Send result: sent or failed.")

    # Relationships
    generated_email = relationship("GeneratedEmail", back_populates="email_logs")

    def __repr__(self) -> str:
        return (
            f"<EmailLog(id={self.id}, recipient='{self.recipient}', "
            f"provider='{self.provider}', status='{self.status}')>"
        )
