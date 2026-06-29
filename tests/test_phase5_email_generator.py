"""
Phase 5 Tests - AI Email Generator validation.

Tests verify:
- Prompt template formatting.
- AI response parsing (valid JSON, code fences, invalid JSON).
- Single email generation with mocked Gemini.
- Batch email generation with partial failures.
- Email regeneration with feedback.
- Database save with correct status ('pending').
- Resume context building (raw lists, JSON strings, empty values).
- Error handling for missing API keys, empty responses, malformed output.

All tests use a mock AI caller — no real Gemini API calls are made.
"""

import json
import sys
from pathlib import Path
from typing import Any, Dict
from unittest.mock import patch

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

# Ensure project root is on sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.models.base import Base
from backend.models.recruiter import Recruiter
from backend.models.generated_email import GeneratedEmail, EmailStatus
from backend.prompts.email_prompts import (
    RECRUITER_EMAIL_SYSTEM_PROMPT,
    RECRUITER_EMAIL_USER_PROMPT,
    RECRUITER_EMAIL_REGENERATE_PROMPT,
)
from backend.services.email_generator import (
    generate_email,
    generate_emails_batch,
    regenerate_email,
    _parse_ai_response,
    _build_resume_context,
)


# =============================================
# Mock AI Responses
# =============================================

MOCK_VALID_RESPONSE = json.dumps({
    "subject": "Experienced Python Engineer — Open to Opportunities at TechCorp",
    "body": (
        "Hi Alice,\n\n"
        "I came across TechCorp's team and was impressed by your work. "
        "As a software engineer with 5 years of experience in Python, FastAPI, and AWS, "
        "I believe I could contribute meaningfully to your engineering team.\n\n"
        "I recently built an AI Resume Analyzer that processed 10,000+ resumes with 95% accuracy. "
        "I'm actively exploring Senior Backend Engineer roles and would love to connect.\n\n"
        "Would you be open to a brief call this week?\n\n"
        "Best regards"
    ),
})

MOCK_VALID_RESPONSE_WITH_FENCES = f"```json\n{MOCK_VALID_RESPONSE}\n```"

MOCK_INVALID_JSON = "This is not JSON at all, just plain text."

MOCK_MISSING_KEYS = json.dumps({"title": "Wrong key", "content": "Wrong key"})

MOCK_EMPTY_SUBJECT = json.dumps({"subject": "", "body": "Some body text"})

MOCK_REGENERATED_RESPONSE = json.dumps({
    "subject": "Passionate Engineer — Eager to Join TechCorp",
    "body": (
        "Hi Alice,\n\n"
        "Following up with a revised note. "
        "My expertise in Python and cloud infrastructure aligns well with TechCorp's mission. "
        "I'd welcome the chance to discuss how I can contribute.\n\n"
        "Best regards"
    ),
})


def _mock_ai_caller(prompt: str) -> str:
    """Mock AI caller that returns a valid response."""
    return MOCK_VALID_RESPONSE


def _mock_ai_caller_with_fences(prompt: str) -> str:
    """Mock AI caller that returns a response wrapped in code fences."""
    return MOCK_VALID_RESPONSE_WITH_FENCES


def _mock_ai_caller_invalid(prompt: str) -> str:
    """Mock AI caller that returns invalid JSON."""
    return MOCK_INVALID_JSON


def _mock_ai_caller_regenerate(prompt: str) -> str:
    """Mock AI caller for regeneration."""
    return MOCK_REGENERATED_RESPONSE


def _mock_ai_caller_error(prompt: str) -> str:
    """Mock AI caller that raises an exception."""
    raise ConnectionError("Simulated API failure")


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
    """Create a sample recruiter in the DB."""
    recruiter = Recruiter(
        name="Alice Johnson",
        company="TechCorp",
        email="alice@techcorp.com",
        role="Senior Recruiter",
        source_file="test.csv",
    )
    db_session.add(recruiter)
    db_session.commit()
    db_session.refresh(recruiter)
    return recruiter


@pytest.fixture
def sample_resume_profile() -> Dict[str, Any]:
    """Sample resume profile dict."""
    return {
        "skills": ["Python", "FastAPI", "AWS", "Docker", "PostgreSQL"],
        "projects": ["AI Resume Analyzer — processed 10,000+ resumes"],
        "education": ["BS Computer Science, MIT"],
        "experience": ["5 years as Software Engineer at TechCorp"],
    }


@pytest.fixture
def sample_resume_profile_json() -> Dict[str, Any]:
    """Sample resume profile with JSON-serialized fields (as from DB)."""
    return {
        "skills": json.dumps(["Python", "FastAPI", "AWS"]),
        "projects": json.dumps(["AI Resume Analyzer"]),
        "education": json.dumps(["BS CS, MIT"]),
        "experience": json.dumps(["5 years at TechCorp"]),
    }


# =============================================
# Prompt Template Tests
# =============================================


class TestPromptTemplates:
    """Tests for prompt template structure and formatting."""

    def test_system_prompt_exists(self) -> None:
        """System prompt should be a non-empty string."""
        assert isinstance(RECRUITER_EMAIL_SYSTEM_PROMPT, str)
        assert len(RECRUITER_EMAIL_SYSTEM_PROMPT) > 50

    def test_user_prompt_has_placeholders(self) -> None:
        """User prompt should contain all required placeholders."""
        assert "{recruiter_name}" in RECRUITER_EMAIL_USER_PROMPT
        assert "{company}" in RECRUITER_EMAIL_USER_PROMPT
        assert "{target_role}" in RECRUITER_EMAIL_USER_PROMPT
        assert "{skills}" in RECRUITER_EMAIL_USER_PROMPT
        assert "{projects}" in RECRUITER_EMAIL_USER_PROMPT
        assert "{education}" in RECRUITER_EMAIL_USER_PROMPT
        assert "{experience}" in RECRUITER_EMAIL_USER_PROMPT

    def test_user_prompt_mentions_150_words(self) -> None:
        """User prompt should enforce the 150-word limit."""
        assert "150" in RECRUITER_EMAIL_USER_PROMPT

    def test_user_prompt_requires_json_output(self) -> None:
        """User prompt should request JSON output format."""
        assert "subject" in RECRUITER_EMAIL_USER_PROMPT
        assert "body" in RECRUITER_EMAIL_USER_PROMPT
        assert "JSON" in RECRUITER_EMAIL_USER_PROMPT

    def test_regenerate_prompt_has_feedback(self) -> None:
        """Regeneration prompt should include feedback placeholder."""
        assert "{feedback}" in RECRUITER_EMAIL_REGENERATE_PROMPT
        assert "{original_subject}" in RECRUITER_EMAIL_REGENERATE_PROMPT
        assert "{original_body}" in RECRUITER_EMAIL_REGENERATE_PROMPT

    def test_user_prompt_formats_correctly(self) -> None:
        """Prompt should format without errors."""
        formatted = RECRUITER_EMAIL_USER_PROMPT.format(
            recruiter_name="Alice",
            company="TechCorp",
            recruiter_role="Recruiter",
            target_role="Engineer",
            skills="Python, SQL",
            projects="Project A",
            education="BS CS",
            experience="5 years",
        )
        assert "Alice" in formatted
        assert "TechCorp" in formatted


# =============================================
# Response Parsing Tests
# =============================================


class TestParseAIResponse:
    """Tests for the _parse_ai_response() function."""

    def test_parse_valid_json(self) -> None:
        """Should parse a valid JSON response."""
        result = _parse_ai_response(MOCK_VALID_RESPONSE)
        assert "subject" in result
        assert "body" in result
        assert len(result["subject"]) > 0
        assert len(result["body"]) > 0

    def test_parse_json_with_code_fences(self) -> None:
        """Should handle markdown code fences around JSON."""
        result = _parse_ai_response(MOCK_VALID_RESPONSE_WITH_FENCES)
        assert "subject" in result
        assert "body" in result

    def test_parse_invalid_json_raises(self) -> None:
        """Should raise ValueError for non-JSON responses."""
        with pytest.raises(ValueError, match="not valid JSON"):
            _parse_ai_response(MOCK_INVALID_JSON)

    def test_parse_missing_keys_raises(self) -> None:
        """Should raise ValueError when subject/body keys are missing."""
        with pytest.raises(ValueError, match="missing required keys"):
            _parse_ai_response(MOCK_MISSING_KEYS)

    def test_parse_empty_subject_raises(self) -> None:
        """Should raise ValueError when subject is empty."""
        with pytest.raises(ValueError, match="empty subject"):
            _parse_ai_response(MOCK_EMPTY_SUBJECT)

    def test_parse_strips_whitespace(self) -> None:
        """Should strip whitespace from subject and body."""
        response = json.dumps({"subject": "  Hello  ", "body": "  World  "})
        result = _parse_ai_response(response)
        assert result["subject"] == "Hello"
        assert result["body"] == "World"


# =============================================
# Resume Context Builder Tests
# =============================================


class TestBuildResumeContext:
    """Tests for the _build_resume_context() function."""

    def test_build_from_lists(self, sample_resume_profile: Dict) -> None:
        """Should format list values into comma-separated strings."""
        context = _build_resume_context(sample_resume_profile)
        assert "Python" in context["skills"]
        assert "FastAPI" in context["skills"]

    def test_build_from_json_strings(self, sample_resume_profile_json: Dict) -> None:
        """Should handle JSON-serialized string values from the DB."""
        context = _build_resume_context(sample_resume_profile_json)
        assert "Python" in context["skills"]

    def test_build_with_empty_values(self) -> None:
        """Should return 'Not provided' for empty fields."""
        context = _build_resume_context({})
        assert context["skills"] == "Not provided"
        assert context["projects"] == "Not provided"

    def test_build_with_none_values(self) -> None:
        """Should handle None values gracefully."""
        context = _build_resume_context({
            "skills": None,
            "projects": None,
            "education": None,
            "experience": None,
        })
        assert context["skills"] == "Not provided"


# =============================================
# Single Email Generation Tests
# =============================================


class TestGenerateEmail:
    """Tests for the generate_email() function."""

    def test_generate_single_email(self, sample_resume_profile: Dict) -> None:
        """Should generate an email with subject and body."""
        result = generate_email(
            recruiter_name="Alice Johnson",
            company="TechCorp",
            target_role="Senior Backend Engineer",
            resume_profile=sample_resume_profile,
            ai_caller=_mock_ai_caller,
        )
        assert "subject" in result
        assert "body" in result
        assert result["status"] == "pending"
        assert result["recruiter_name"] == "Alice Johnson"
        assert result["company"] == "TechCorp"

    def test_generate_and_save_to_db(
        self, db_session, sample_recruiter, sample_resume_profile: Dict
    ) -> None:
        """Should save the generated email to the database."""
        result = generate_email(
            recruiter_name=sample_recruiter.name,
            company=sample_recruiter.company,
            target_role="Engineer",
            resume_profile=sample_resume_profile,
            recruiter_id=sample_recruiter.id,
            session=db_session,
            ai_caller=_mock_ai_caller,
        )
        db_session.commit()

        assert "email_id" in result

        # Verify in DB
        saved = db_session.query(GeneratedEmail).first()
        assert saved is not None
        assert saved.status == EmailStatus.PENDING
        assert saved.recruiter_id == sample_recruiter.id
        assert len(saved.subject) > 0
        assert len(saved.body) > 0

    def test_generate_with_code_fences(self, sample_resume_profile: Dict) -> None:
        """Should handle AI responses wrapped in code fences."""
        result = generate_email(
            recruiter_name="Bob",
            company="DataInc",
            target_role="Engineer",
            resume_profile=sample_resume_profile,
            ai_caller=_mock_ai_caller_with_fences,
        )
        assert "subject" in result
        assert len(result["body"]) > 0

    def test_generate_with_invalid_response_raises(self, sample_resume_profile: Dict) -> None:
        """Should raise ValueError when AI returns invalid JSON."""
        with pytest.raises(ValueError):
            generate_email(
                recruiter_name="Test",
                company="Test",
                target_role="Engineer",
                resume_profile=sample_resume_profile,
                ai_caller=_mock_ai_caller_invalid,
            )

    def test_generate_with_api_error_raises(self, sample_resume_profile: Dict) -> None:
        """Should propagate API errors."""
        with pytest.raises(ConnectionError):
            generate_email(
                recruiter_name="Test",
                company="Test",
                target_role="Engineer",
                resume_profile=sample_resume_profile,
                ai_caller=_mock_ai_caller_error,
            )


# =============================================
# Batch Generation Tests
# =============================================


class TestGenerateEmailsBatch:
    """Tests for the generate_emails_batch() function."""

    def test_batch_generation(
        self, db_session, sample_resume_profile: Dict
    ) -> None:
        """Should generate emails for multiple recruiters."""
        # Create recruiters in DB
        recruiters_data = []
        for i, name in enumerate(["Alice", "Bob", "Carol"]):
            r = Recruiter(
                name=name, company=f"Company{i}", email=f"{name.lower()}@test.com"
            )
            db_session.add(r)
            db_session.flush()
            recruiters_data.append({
                "id": r.id, "name": name, "company": f"Company{i}", "role": "Recruiter",
            })
        db_session.commit()

        result = generate_emails_batch(
            recruiters=recruiters_data,
            target_role="Engineer",
            resume_profile=sample_resume_profile,
            session=db_session,
            ai_caller=_mock_ai_caller,
        )
        db_session.commit()

        assert result["total"] == 3
        assert result["successful"] == 3
        assert result["failed"] == 0
        assert len(result["results"]) == 3

        # Verify all saved in DB
        count = db_session.query(GeneratedEmail).count()
        assert count == 3

    def test_batch_handles_partial_failure(self, sample_resume_profile: Dict) -> None:
        """Should continue processing when individual emails fail."""
        call_count = 0

        def _flaky_caller(prompt: str) -> str:
            nonlocal call_count
            call_count += 1
            if call_count == 2:
                raise ConnectionError("Simulated failure")
            return MOCK_VALID_RESPONSE

        recruiters = [
            {"name": "Alice", "company": "A"},
            {"name": "Bob", "company": "B"},
            {"name": "Carol", "company": "C"},
        ]

        result = generate_emails_batch(
            recruiters=recruiters,
            target_role="Engineer",
            resume_profile=sample_resume_profile,
            ai_caller=_flaky_caller,
        )

        assert result["total"] == 3
        assert result["successful"] == 2
        assert result["failed"] == 1
        assert len(result["errors"]) == 1

    def test_batch_empty_list(self, sample_resume_profile: Dict) -> None:
        """Should handle empty recruiter list."""
        result = generate_emails_batch(
            recruiters=[],
            target_role="Engineer",
            resume_profile=sample_resume_profile,
            ai_caller=_mock_ai_caller,
        )
        assert result["total"] == 0
        assert result["successful"] == 0


# =============================================
# Regeneration Tests
# =============================================


class TestRegenerateEmail:
    """Tests for the regenerate_email() function."""

    def test_regenerate_with_feedback(self, sample_resume_profile: Dict) -> None:
        """Should regenerate an email using the feedback prompt."""
        result = regenerate_email(
            original_subject="Old Subject",
            original_body="Old body text",
            recruiter_name="Alice",
            company="TechCorp",
            target_role="Engineer",
            resume_profile=sample_resume_profile,
            feedback="Make it more enthusiastic",
            ai_caller=_mock_ai_caller_regenerate,
        )
        assert "subject" in result
        assert "body" in result
        assert result["status"] == "pending"

    def test_regenerate_saves_to_db(
        self, db_session, sample_recruiter, sample_resume_profile: Dict
    ) -> None:
        """Should save the regenerated email to DB."""
        result = regenerate_email(
            original_subject="Old",
            original_body="Old body",
            recruiter_name=sample_recruiter.name,
            company=sample_recruiter.company,
            target_role="Engineer",
            resume_profile=sample_resume_profile,
            feedback="Better tone",
            recruiter_id=sample_recruiter.id,
            session=db_session,
            ai_caller=_mock_ai_caller_regenerate,
        )
        db_session.commit()

        assert "email_id" in result
        saved = db_session.query(GeneratedEmail).first()
        assert saved is not None
        assert saved.status == EmailStatus.PENDING
