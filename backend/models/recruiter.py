"""
Recruiter Model - ORM representation of imported recruiter records.

Fields match the PLAN.md 'recruiters' table specification:
id, name, company, email, role, source_file, created_at
"""

from sqlalchemy import Column, Integer, String
from sqlalchemy.orm import relationship

from backend.models.base import Base, TimestampMixin


class Recruiter(Base, TimestampMixin):
    """
    Represents a recruiter imported from CSV, Excel, or PDF.

    Attributes:
        id: Primary key.
        name: Recruiter's full name.
        company: Company the recruiter works for.
        email: Recruiter's email address (unique, used for deduplication).
        role: Recruiter's job title or role.
        source_file: Filename of the uploaded file this record came from.
        created_at: Timestamp when the record was created (from TimestampMixin).
        generated_emails: Relationship to emails generated for this recruiter.
    """

    __tablename__ = "recruiters"

    id: int = Column(Integer, primary_key=True, autoincrement=True)
    name: str = Column(String(255), nullable=False)
    company: str = Column(String(255), nullable=True)
    email: str = Column(String(255), nullable=False, unique=True, index=True)
    role: str = Column(String(255), nullable=True)
    source_file: str = Column(String(500), nullable=True)

    # Relationships
    generated_emails = relationship(
        "GeneratedEmail",
        back_populates="recruiter",
        cascade="all, delete-orphan",
    )

    def __repr__(self) -> str:
        return f"<Recruiter(id={self.id}, name='{self.name}', email='{self.email}')>"
