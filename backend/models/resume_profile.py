"""
ResumeProfile Model - ORM representation of parsed resume data.

Fields match the PLAN.md 'resume_profiles' table specification:
id, resume_name, parsed_text, skills, projects, education, experience, created_at

JSON fields (skills, projects, education, experience) are stored as
TEXT and serialized/deserialized at the application layer.
"""

from sqlalchemy import Column, Integer, String, Text

from backend.models.base import Base, TimestampMixin


class ResumeProfile(Base, TimestampMixin):
    """
    Represents a parsed resume with extracted structured data.

    Attributes:
        id: Primary key.
        resume_name: Original filename of the uploaded resume.
        parsed_text: Full extracted text from the resume PDF.
        skills: JSON-serialized list of skills.
        projects: JSON-serialized list of projects.
        education: JSON-serialized list of education entries.
        experience: JSON-serialized list of experience entries.
        created_at: Timestamp when the record was created (from TimestampMixin).
    """

    __tablename__ = "resume_profiles"

    id: int = Column(Integer, primary_key=True, autoincrement=True)
    resume_name: str = Column(String(500), nullable=False)
    parsed_text: str = Column(Text, nullable=True)
    skills: str = Column(Text, nullable=True, doc="JSON-serialized list of skills.")
    projects: str = Column(Text, nullable=True, doc="JSON-serialized list of projects.")
    education: str = Column(Text, nullable=True, doc="JSON-serialized list of education entries.")
    experience: str = Column(Text, nullable=True, doc="JSON-serialized list of experience entries.")

    def __repr__(self) -> str:
        return f"<ResumeProfile(id={self.id}, resume_name='{self.resume_name}')>"
