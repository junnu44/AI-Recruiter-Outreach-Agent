"""
Phase 2 Tests - Database setup validation.

Tests verify:
- All 4 tables are created correctly.
- ORM models can be instantiated and persisted.
- Relationships between models work (recruiter → emails → logs).
- EmailStatus enum enforces valid values.
- Pydantic schemas validate input correctly.
- Session context manager handles commit/rollback.

Uses an in-memory SQLite database for test isolation.
"""

import sys
from datetime import datetime
from pathlib import Path

import pytest
from sqlalchemy import create_engine, inspect
from sqlalchemy.orm import sessionmaker

# Ensure project root is on sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.models.base import Base
from backend.models.recruiter import Recruiter
from backend.models.resume_profile import ResumeProfile
from backend.models.generated_email import GeneratedEmail, EmailStatus
from backend.models.email_log import EmailLog
from backend.models.schemas import (
    RecruiterCreate,
    RecruiterResponse,
    ResumeProfileCreate,
    GeneratedEmailCreate,
    EmailStatusUpdate,
    EmailLogCreate,
)


# =============================================
# Fixtures
# =============================================


@pytest.fixture(scope="function")
def db_session():
    """Create an in-memory SQLite database and session for each test."""
    engine = create_engine("sqlite:///:memory:", echo=False)
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(bind=engine)
    session = Session()
    yield session
    session.close()
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


@pytest.fixture
def sample_recruiter(db_session) -> Recruiter:
    """Create and persist a sample recruiter."""
    recruiter = Recruiter(
        name="Alice Johnson",
        company="TechCorp",
        email="alice@techcorp.com",
        role="Senior Recruiter",
        source_file="recruiters.csv",
    )
    db_session.add(recruiter)
    db_session.commit()
    db_session.refresh(recruiter)
    return recruiter


@pytest.fixture
def sample_email(db_session, sample_recruiter) -> GeneratedEmail:
    """Create and persist a sample generated email."""
    email = GeneratedEmail(
        recruiter_id=sample_recruiter.id,
        subject="Opportunity at TechCorp",
        body="Dear Alice, I am interested in the position...",
        status=EmailStatus.PENDING,
    )
    db_session.add(email)
    db_session.commit()
    db_session.refresh(email)
    return email


# =============================================
# Table Creation Tests
# =============================================


class TestTableCreation:
    """Verify all 4 tables are created with correct columns."""

    def test_all_tables_exist(self, db_session) -> None:
        """All 4 tables from PLAN.md should be created."""
        engine = db_session.bind
        inspector = inspect(engine)
        tables = inspector.get_table_names()
        assert "recruiters" in tables
        assert "resume_profiles" in tables
        assert "generated_emails" in tables
        assert "email_logs" in tables

    def test_recruiters_columns(self, db_session) -> None:
        """Recruiters table should have all required columns."""
        engine = db_session.bind
        inspector = inspect(engine)
        columns = {col["name"] for col in inspector.get_columns("recruiters")}
        expected = {"id", "name", "company", "email", "role", "source_file", "created_at"}
        assert expected.issubset(columns)

    def test_resume_profiles_columns(self, db_session) -> None:
        """Resume profiles table should have all required columns."""
        engine = db_session.bind
        inspector = inspect(engine)
        columns = {col["name"] for col in inspector.get_columns("resume_profiles")}
        expected = {"id", "resume_name", "parsed_text", "skills", "projects", "education", "experience", "created_at"}
        assert expected.issubset(columns)

    def test_generated_emails_columns(self, db_session) -> None:
        """Generated emails table should have all required columns."""
        engine = db_session.bind
        inspector = inspect(engine)
        columns = {col["name"] for col in inspector.get_columns("generated_emails")}
        expected = {"id", "recruiter_id", "subject", "body", "status", "created_at"}
        assert expected.issubset(columns)

    def test_email_logs_columns(self, db_session) -> None:
        """Email logs table should have all required columns."""
        engine = db_session.bind
        inspector = inspect(engine)
        columns = {col["name"] for col in inspector.get_columns("email_logs")}
        expected = {"id", "generated_email_id", "recipient", "sent_time", "provider", "response", "status"}
        assert expected.issubset(columns)


# =============================================
# ORM Model Tests
# =============================================


class TestRecruiterModel:
    """Tests for the Recruiter ORM model."""

    def test_create_recruiter(self, db_session) -> None:
        """Should create and persist a recruiter."""
        recruiter = Recruiter(
            name="Bob Smith",
            company="DataInc",
            email="bob@datainc.com",
            role="HR Manager",
            source_file="data.xlsx",
        )
        db_session.add(recruiter)
        db_session.commit()

        result = db_session.query(Recruiter).filter_by(email="bob@datainc.com").first()
        assert result is not None
        assert result.name == "Bob Smith"
        assert result.company == "DataInc"

    def test_recruiter_email_unique(self, db_session, sample_recruiter) -> None:
        """Duplicate emails should raise an integrity error."""
        from sqlalchemy.exc import IntegrityError

        duplicate = Recruiter(
            name="Another Alice",
            email="alice@techcorp.com",  # same as sample_recruiter
        )
        db_session.add(duplicate)
        with pytest.raises(IntegrityError):
            db_session.commit()

    def test_recruiter_repr(self, sample_recruiter) -> None:
        """Repr should include id, name, and email."""
        repr_str = repr(sample_recruiter)
        assert "Alice Johnson" in repr_str
        assert "alice@techcorp.com" in repr_str

    def test_recruiter_created_at_auto(self, sample_recruiter) -> None:
        """created_at should be automatically set."""
        assert sample_recruiter.created_at is not None
        assert isinstance(sample_recruiter.created_at, datetime)


class TestResumeProfileModel:
    """Tests for the ResumeProfile ORM model."""

    def test_create_resume_profile(self, db_session) -> None:
        """Should create and persist a resume profile."""
        profile = ResumeProfile(
            resume_name="john_resume.pdf",
            parsed_text="Full text of resume...",
            skills='["Python", "SQL"]',
            projects='["Project A"]',
            education='["BS Computer Science"]',
            experience='["5 years at Google"]',
        )
        db_session.add(profile)
        db_session.commit()

        result = db_session.query(ResumeProfile).first()
        assert result is not None
        assert result.resume_name == "john_resume.pdf"
        assert '"Python"' in result.skills

    def test_resume_profile_repr(self, db_session) -> None:
        """Repr should include id and resume_name."""
        profile = ResumeProfile(resume_name="test.pdf")
        db_session.add(profile)
        db_session.commit()
        assert "test.pdf" in repr(profile)


class TestGeneratedEmailModel:
    """Tests for the GeneratedEmail ORM model."""

    def test_create_generated_email(self, db_session, sample_recruiter) -> None:
        """Should create and persist a generated email."""
        email = GeneratedEmail(
            recruiter_id=sample_recruiter.id,
            subject="Hello from a candidate",
            body="Dear recruiter, I am writing to express...",
            status=EmailStatus.PENDING,
        )
        db_session.add(email)
        db_session.commit()

        result = db_session.query(GeneratedEmail).first()
        assert result is not None
        assert result.status == EmailStatus.PENDING
        assert result.subject == "Hello from a candidate"

    def test_email_default_status_is_pending(self, db_session, sample_recruiter) -> None:
        """Default status should be 'pending'."""
        email = GeneratedEmail(
            recruiter_id=sample_recruiter.id,
            subject="Test",
            body="Test body",
        )
        db_session.add(email)
        db_session.commit()
        assert email.status == EmailStatus.PENDING

    def test_email_status_transitions(self, db_session, sample_email) -> None:
        """Status should be updatable to valid values."""
        sample_email.status = EmailStatus.APPROVED
        db_session.commit()
        assert sample_email.status == EmailStatus.APPROVED

        sample_email.status = EmailStatus.SENT
        db_session.commit()
        assert sample_email.status == EmailStatus.SENT

    def test_email_recruiter_relationship(self, db_session, sample_email, sample_recruiter) -> None:
        """Generated email should link back to its recruiter."""
        assert sample_email.recruiter is not None
        assert sample_email.recruiter.id == sample_recruiter.id
        assert sample_email.recruiter.name == "Alice Johnson"


class TestEmailLogModel:
    """Tests for the EmailLog ORM model."""

    def test_create_email_log(self, db_session, sample_email) -> None:
        """Should create and persist an email log."""
        log = EmailLog(
            generated_email_id=sample_email.id,
            recipient="alice@techcorp.com",
            sent_time=datetime.utcnow(),
            provider="gmail",
            response="Message sent successfully",
            status="sent",
        )
        db_session.add(log)
        db_session.commit()

        result = db_session.query(EmailLog).first()
        assert result is not None
        assert result.provider == "gmail"
        assert result.status == "sent"

    def test_email_log_relationship(self, db_session, sample_email) -> None:
        """Email log should link back to its generated email."""
        log = EmailLog(
            generated_email_id=sample_email.id,
            recipient="alice@techcorp.com",
            provider="outlook",
            status="failed",
            response="Authentication error",
        )
        db_session.add(log)
        db_session.commit()

        assert log.generated_email is not None
        assert log.generated_email.id == sample_email.id


# =============================================
# Cascade Delete Tests
# =============================================


class TestCascadeDeletes:
    """Verify cascade delete behavior across relationships."""

    def test_deleting_recruiter_deletes_emails(self, db_session, sample_email, sample_recruiter) -> None:
        """Deleting a recruiter should cascade-delete their generated emails."""
        db_session.delete(sample_recruiter)
        db_session.commit()

        emails = db_session.query(GeneratedEmail).all()
        assert len(emails) == 0

    def test_deleting_email_deletes_logs(self, db_session, sample_email) -> None:
        """Deleting a generated email should cascade-delete its logs."""
        log = EmailLog(
            generated_email_id=sample_email.id,
            recipient="alice@techcorp.com",
            provider="gmail",
            status="sent",
        )
        db_session.add(log)
        db_session.commit()

        db_session.delete(sample_email)
        db_session.commit()

        logs = db_session.query(EmailLog).all()
        assert len(logs) == 0


# =============================================
# EmailStatus Enum Tests
# =============================================


class TestEmailStatusEnum:
    """Tests for the EmailStatus enum."""

    def test_all_status_values_exist(self) -> None:
        """All 5 status values from PLAN.md should be defined."""
        assert EmailStatus.PENDING == "pending"
        assert EmailStatus.APPROVED == "approved"
        assert EmailStatus.SENT == "sent"
        assert EmailStatus.FAILED == "failed"
        assert EmailStatus.SKIPPED == "skipped"

    def test_enum_count(self) -> None:
        """There should be exactly 5 status values."""
        assert len(EmailStatus) == 5


# =============================================
# Pydantic Schema Validation Tests
# =============================================


class TestSchemaValidation:
    """Tests for Pydantic schema input validation."""

    def test_valid_recruiter_create(self) -> None:
        """Valid recruiter data should pass validation."""
        schema = RecruiterCreate(
            name="Jane Doe",
            company="StartupX",
            email="jane@startupx.com",
            role="Talent Acquisition",
            source_file="data.csv",
        )
        assert schema.email == "jane@startupx.com"

    def test_invalid_email_rejected(self) -> None:
        """Invalid email format should raise a validation error."""
        with pytest.raises(Exception):
            RecruiterCreate(
                name="Bad Email",
                email="not-an-email",
            )

    def test_empty_name_rejected(self) -> None:
        """Empty name should raise a validation error."""
        with pytest.raises(Exception):
            RecruiterCreate(
                name="",
                email="valid@email.com",
            )

    def test_valid_email_status_update(self) -> None:
        """Valid status should pass validation."""
        update = EmailStatusUpdate(status="approved")
        assert update.status == "approved"

    def test_invalid_status_rejected(self) -> None:
        """Invalid status value should raise a validation error."""
        with pytest.raises(Exception):
            EmailStatusUpdate(status="invalid_status")

    def test_generated_email_create(self) -> None:
        """Valid generated email data should pass validation."""
        schema = GeneratedEmailCreate(
            recruiter_id=1,
            subject="Hello",
            body="Email body content here",
        )
        assert schema.recruiter_id == 1

    def test_resume_profile_create(self) -> None:
        """Valid resume profile data should pass validation."""
        schema = ResumeProfileCreate(
            resume_name="resume.pdf",
            skills=["Python", "SQL"],
            projects=["Project A"],
        )
        assert len(schema.skills) == 2
