"""
Pydantic Schemas - Request/Response validation models.

Schemas are separated from ORM models (Rule 8) and used for
API validation and data transfer (Rule 9).
"""

from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, EmailStr, Field, field_validator


# =============================================
# Recruiter Schemas
# =============================================


class RecruiterBase(BaseModel):
    """Shared fields for recruiter data."""

    name: str = Field(..., min_length=1, max_length=255, description="Recruiter's full name.")
    company: Optional[str] = Field(None, max_length=255, description="Company name.")
    email: str = Field(..., min_length=5, max_length=255, description="Recruiter's email address.")
    role: Optional[str] = Field(None, max_length=255, description="Recruiter's job title.")

    @field_validator("email")
    @classmethod
    def validate_email_format(cls, value: str) -> str:
        """Basic email format validation."""
        value = value.strip().lower()
        if "@" not in value or "." not in value.split("@")[-1]:
            raise ValueError(f"Invalid email format: {value}")
        return value


class RecruiterCreate(RecruiterBase):
    """Schema for creating a new recruiter record."""

    source_file: Optional[str] = Field(None, max_length=500, description="Source filename.")


class RecruiterResponse(RecruiterBase):
    """Schema for recruiter API responses."""

    id: int
    source_file: Optional[str] = None
    created_at: datetime

    model_config = {"from_attributes": True}


# =============================================
# Resume Profile Schemas
# =============================================


class ResumeProfileBase(BaseModel):
    """Shared fields for resume profile data."""

    resume_name: str = Field(..., min_length=1, max_length=500, description="Resume filename.")


class ResumeProfileCreate(ResumeProfileBase):
    """Schema for creating a new resume profile."""

    parsed_text: Optional[str] = None
    skills: Optional[List[str]] = Field(default_factory=list)
    projects: Optional[List[str]] = Field(default_factory=list)
    education: Optional[List[str]] = Field(default_factory=list)
    experience: Optional[List[str]] = Field(default_factory=list)


class ResumeProfileResponse(ResumeProfileBase):
    """Schema for resume profile API responses."""

    id: int
    parsed_text: Optional[str] = None
    skills: Optional[str] = None
    projects: Optional[str] = None
    education: Optional[str] = None
    experience: Optional[str] = None
    created_at: datetime

    model_config = {"from_attributes": True}


# =============================================
# Generated Email Schemas
# =============================================


class GeneratedEmailBase(BaseModel):
    """Shared fields for generated email data."""

    subject: str = Field(..., min_length=1, max_length=500, description="Email subject line.")
    body: str = Field(..., min_length=1, description="Email body text.")


class GeneratedEmailCreate(GeneratedEmailBase):
    """Schema for creating a new generated email."""

    recruiter_id: int = Field(..., description="ID of the target recruiter.")


class GeneratedEmailResponse(GeneratedEmailBase):
    """Schema for generated email API responses."""

    id: int
    recruiter_id: int
    status: str
    created_at: datetime

    model_config = {"from_attributes": True}


class EmailStatusUpdate(BaseModel):
    """Schema for updating an email's status."""

    status: str = Field(..., description="New status: approved, skipped, sent, failed.")

    @field_validator("status")
    @classmethod
    def validate_status(cls, value: str) -> str:
        """Ensure status is one of the allowed values."""
        allowed = {"pending", "approved", "sent", "failed", "skipped"}
        value = value.strip().lower()
        if value not in allowed:
            raise ValueError(f"Invalid status '{value}'. Allowed: {allowed}")
        return value


# =============================================
# Email Log Schemas
# =============================================


class EmailLogCreate(BaseModel):
    """Schema for creating a new email log entry."""

    generated_email_id: int = Field(..., description="ID of the generated email.")
    recipient: str = Field(..., max_length=255, description="Recipient email address.")
    provider: Optional[str] = Field(None, max_length=50, description="Email provider used.")
    response: Optional[str] = Field(None, description="Provider response or error.")
    status: Optional[str] = Field(None, max_length=50, description="Send result.")


class EmailLogResponse(BaseModel):
    """Schema for email log API responses."""

    id: int
    generated_email_id: int
    recipient: str
    sent_time: Optional[datetime] = None
    provider: Optional[str] = None
    response: Optional[str] = None
    status: Optional[str] = None

    model_config = {"from_attributes": True}
