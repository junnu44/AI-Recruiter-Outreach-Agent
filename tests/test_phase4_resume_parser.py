"""
Phase 4 Tests - Resume Parser validation.

Tests verify:
- Text extraction from PDF resumes.
- Skills extraction and deduplication.
- Projects extraction.
- Education extraction.
- Experience extraction.
- Section header detection with variations.
- Database save with JSON serialization.
- High-level parse_resume() end-to-end flow.
- Error handling for missing/invalid files.

Uses programmatically generated PDFs and in-memory SQLite for isolation.
"""

import json
import sys
from pathlib import Path
from typing import List

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

# Ensure project root is on sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.models.base import Base
from backend.models.resume_profile import ResumeProfile
from backend.services.resume_parser import (
    extract_text,
    extract_skills,
    extract_projects,
    extract_education,
    extract_experience,
    save_resume_profile,
    parse_resume,
    _identify_sections,
)


# =============================================
# Helper: Generate Test PDFs
# =============================================

def _create_pdf(path: Path, text_content: str) -> Path:
    """
    Create a simple PDF file with the given text content.

    Uses pdfplumber's companion library or fitz (PyMuPDF) to write.
    """
    import fitz  # PyMuPDF

    doc = fitz.open()
    page = doc.new_page()
    # Write text at the top of the page
    text_point = fitz.Point(72, 72)  # 1 inch margin
    page.insert_text(text_point, text_content, fontsize=10)
    doc.save(str(path))
    doc.close()
    return path


SAMPLE_RESUME_TEXT = """John Doe
john.doe@email.com | (555) 123-4567 | LinkedIn: linkedin.com/in/johndoe

Summary
Experienced software engineer with 5+ years in backend development.

Skills
Python, JavaScript, SQL, Docker, AWS, Kubernetes, React, FastAPI, PostgreSQL

Experience
Senior Software Engineer | TechCorp Inc. | 2021 - Present
Led a team of 5 engineers building microservices architecture.
Reduced API latency by 40% through caching and query optimization.

Software Engineer | DataSoft LLC | 2018 - 2021
Developed REST APIs using FastAPI and Django.
Implemented CI/CD pipelines using GitHub Actions.

Projects
AI Resume Analyzer
Built an NLP-powered resume parser using Python and spaCy.
Processed 10,000+ resumes with 95% accuracy.

Real-time Chat Application
Developed a WebSocket-based chat app using Node.js and React.
Supported 500+ concurrent users.

Education
Bachelor of Science in Computer Science
MIT | 2014 - 2018
GPA: 3.8/4.0

Certifications
AWS Solutions Architect - Associate
"""

MINIMAL_RESUME_TEXT = """Jane Smith
jane@email.com

Skills
Python, SQL

Experience
Developer at StartupX | 2020 - Present
"""

NO_SECTIONS_TEXT = """Just a plain text document
with no recognizable resume sections.
This should still extract but find no structured data.
"""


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
def sample_pdf(tmp_path: Path) -> Path:
    """Create a sample resume PDF with full sections."""
    return _create_pdf(tmp_path / "resume.pdf", SAMPLE_RESUME_TEXT)


@pytest.fixture
def minimal_pdf(tmp_path: Path) -> Path:
    """Create a minimal resume PDF."""
    return _create_pdf(tmp_path / "minimal.pdf", MINIMAL_RESUME_TEXT)


@pytest.fixture
def no_sections_pdf(tmp_path: Path) -> Path:
    """Create a PDF with no recognizable resume sections."""
    return _create_pdf(tmp_path / "plain.pdf", NO_SECTIONS_TEXT)


@pytest.fixture
def empty_pdf(tmp_path: Path) -> Path:
    """Create an empty PDF (no text content)."""
    import fitz
    doc = fitz.open()
    doc.new_page()  # Empty page
    path = tmp_path / "empty.pdf"
    doc.save(str(path))
    doc.close()
    return path


# =============================================
# Text Extraction Tests
# =============================================


class TestExtractText:
    """Tests for the extract_text() function."""

    def test_extract_from_valid_pdf(self, sample_pdf: Path) -> None:
        """Should extract text from a valid PDF resume."""
        text = extract_text(str(sample_pdf))
        assert len(text) > 0
        assert "John Doe" in text
        assert "Python" in text

    def test_extract_preserves_content(self, sample_pdf: Path) -> None:
        """Extracted text should contain key resume information."""
        text = extract_text(str(sample_pdf))
        assert "john.doe@email.com" in text
        assert "TechCorp" in text

    def test_file_not_found(self) -> None:
        """Should raise FileNotFoundError for non-existent file."""
        with pytest.raises(FileNotFoundError):
            extract_text("/nonexistent/resume.pdf")

    def test_empty_pdf_raises(self, empty_pdf: Path) -> None:
        """Should raise ValueError for a PDF with no text."""
        with pytest.raises(ValueError, match="No text could be extracted"):
            extract_text(str(empty_pdf))

    def test_minimal_pdf_extracts(self, minimal_pdf: Path) -> None:
        """Should extract text from a minimal resume."""
        text = extract_text(str(minimal_pdf))
        assert "Jane Smith" in text
        assert "Python" in text


# =============================================
# Skills Extraction Tests
# =============================================


class TestExtractSkills:
    """Tests for the extract_skills() function."""

    def test_extract_skills_from_resume(self) -> None:
        """Should extract skills from the Skills section."""
        skills = extract_skills(SAMPLE_RESUME_TEXT)
        assert len(skills) > 0
        # Check some expected skills
        skill_lower = [s.lower() for s in skills]
        assert "python" in skill_lower
        assert "sql" in skill_lower
        assert "docker" in skill_lower

    def test_skills_are_deduplicated(self) -> None:
        """Duplicate skills should be removed."""
        text = "Skills\nPython, SQL, Python, Docker, SQL"
        skills = extract_skills(text)
        skill_lower = [s.lower() for s in skills]
        assert skill_lower.count("python") == 1
        assert skill_lower.count("sql") == 1

    def test_no_skills_section(self) -> None:
        """Should return empty list when no Skills section found."""
        skills = extract_skills(NO_SECTIONS_TEXT)
        assert skills == []

    def test_minimal_skills(self) -> None:
        """Should extract skills from a minimal resume."""
        skills = extract_skills(MINIMAL_RESUME_TEXT)
        assert len(skills) >= 2
        skill_lower = [s.lower() for s in skills]
        assert "python" in skill_lower
        assert "sql" in skill_lower

    def test_skills_with_various_delimiters(self) -> None:
        """Should handle multiple delimiter types."""
        text = "Skills\nPython | Java; C++ • Docker"
        skills = extract_skills(text)
        assert len(skills) >= 3


# =============================================
# Projects Extraction Tests
# =============================================


class TestExtractProjects:
    """Tests for the extract_projects() function."""

    def test_extract_projects_from_resume(self) -> None:
        """Should extract projects from the Projects section."""
        projects = extract_projects(SAMPLE_RESUME_TEXT)
        assert len(projects) > 0
        all_text = " ".join(projects).lower()
        assert "resume" in all_text or "chat" in all_text

    def test_no_projects_section(self) -> None:
        """Should return empty list when no Projects section found."""
        projects = extract_projects(NO_SECTIONS_TEXT)
        assert projects == []

    def test_projects_strips_bullets(self) -> None:
        """Bullet characters should be stripped from project entries."""
        text = "Projects\n• Project Alpha\n• Project Beta"
        projects = extract_projects(text)
        for p in projects:
            assert not p.startswith("•")


# =============================================
# Education Extraction Tests
# =============================================


class TestExtractEducation:
    """Tests for the extract_education() function."""

    def test_extract_education_from_resume(self) -> None:
        """Should extract education entries."""
        education = extract_education(SAMPLE_RESUME_TEXT)
        assert len(education) > 0
        all_text = " ".join(education).lower()
        assert "computer science" in all_text or "mit" in all_text or "bachelor" in all_text

    def test_no_education_section(self) -> None:
        """Should return empty list when no Education section found."""
        education = extract_education(NO_SECTIONS_TEXT)
        assert education == []


# =============================================
# Experience Extraction Tests
# =============================================


class TestExtractExperience:
    """Tests for the extract_experience() function."""

    def test_extract_experience_from_resume(self) -> None:
        """Should extract experience entries."""
        experience = extract_experience(SAMPLE_RESUME_TEXT)
        assert len(experience) > 0
        all_text = " ".join(experience).lower()
        assert "techcorp" in all_text or "engineer" in all_text

    def test_no_experience_section(self) -> None:
        """Should return empty list when no Experience section found."""
        experience = extract_experience(NO_SECTIONS_TEXT)
        assert experience == []

    def test_minimal_experience(self) -> None:
        """Should extract from a minimal experience section."""
        experience = extract_experience(MINIMAL_RESUME_TEXT)
        assert len(experience) > 0


# =============================================
# Section Detection Tests
# =============================================


class TestSectionDetection:
    """Tests for section header detection."""

    def test_all_sections_detected(self) -> None:
        """All four sections should be detected in the sample resume."""
        sections = _identify_sections(SAMPLE_RESUME_TEXT)
        assert len(sections["skills"]) > 0
        assert len(sections["projects"]) > 0
        assert len(sections["education"]) > 0
        assert len(sections["experience"]) > 0

    def test_alternative_headers(self) -> None:
        """Should detect alternative section header names."""
        text = (
            "Technical Skills\n"
            "Python, Java\n\n"
            "Work Experience\n"
            "Engineer at Corp\n\n"
            "Academic Background\n"
            "BS in CS\n\n"
            "Key Projects\n"
            "Project X\n"
        )
        sections = _identify_sections(text)
        assert len(sections["skills"]) > 0
        assert len(sections["experience"]) > 0
        assert len(sections["education"]) > 0
        assert len(sections["projects"]) > 0

    def test_no_sections_returns_empty(self) -> None:
        """Text with no section headers should return empty lists."""
        sections = _identify_sections(NO_SECTIONS_TEXT)
        assert all(len(v) == 0 for v in sections.values())


# =============================================
# Save Resume Profile Tests
# =============================================


class TestSaveResumeProfile:
    """Tests for the save_resume_profile() function."""

    def test_save_profile(self, db_session) -> None:
        """Should save a resume profile to the database."""
        profile = save_resume_profile(
            resume_name="test_resume.pdf",
            parsed_text="Full resume text here",
            skills=["Python", "SQL"],
            projects=["Project A"],
            education=["BS Computer Science"],
            experience=["5 years at Google"],
            session=db_session,
        )
        db_session.commit()

        assert profile.id is not None
        assert profile.resume_name == "test_resume.pdf"

        # Verify JSON serialization
        stored = db_session.query(ResumeProfile).first()
        assert stored is not None
        assert json.loads(stored.skills) == ["Python", "SQL"]
        assert json.loads(stored.projects) == ["Project A"]

    def test_save_empty_lists(self, db_session) -> None:
        """Should handle empty list fields gracefully."""
        profile = save_resume_profile(
            resume_name="empty_resume.pdf",
            parsed_text="Some text",
            skills=[],
            projects=[],
            education=[],
            experience=[],
            session=db_session,
        )
        db_session.commit()

        stored = db_session.query(ResumeProfile).first()
        assert json.loads(stored.skills) == []

    def test_save_empty_name_raises(self, db_session) -> None:
        """Should raise ValueError when resume_name is empty."""
        with pytest.raises(ValueError, match="resume_name cannot be empty"):
            save_resume_profile(
                resume_name="",
                parsed_text="text",
                skills=[],
                projects=[],
                education=[],
                experience=[],
                session=db_session,
            )

    def test_save_multiple_profiles(self, db_session) -> None:
        """Should support saving multiple resume profiles."""
        for i in range(3):
            save_resume_profile(
                resume_name=f"resume_{i}.pdf",
                parsed_text=f"Text {i}",
                skills=[f"Skill{i}"],
                projects=[],
                education=[],
                experience=[],
                session=db_session,
            )
        db_session.commit()

        count = db_session.query(ResumeProfile).count()
        assert count == 3


# =============================================
# End-to-End Parse Resume Tests
# =============================================


class TestParseResume:
    """Tests for the high-level parse_resume() function."""

    def test_parse_resume_end_to_end(self, db_session, sample_pdf: Path) -> None:
        """Full pipeline: extract → parse → save should work."""
        result = parse_resume(str(sample_pdf), session=db_session)
        db_session.commit()

        assert result["resume_name"] == "resume.pdf"
        assert result["parsed_text_length"] > 0
        assert isinstance(result["skills"], list)
        assert isinstance(result["projects"], list)
        assert isinstance(result["education"], list)
        assert isinstance(result["experience"], list)

        # Verify saved in DB
        count = db_session.query(ResumeProfile).count()
        assert count == 1

    def test_parse_minimal_resume(self, db_session, minimal_pdf: Path) -> None:
        """Should handle a minimal resume with few sections."""
        result = parse_resume(str(minimal_pdf), session=db_session)
        db_session.commit()

        assert result["resume_name"] == "minimal.pdf"
        assert len(result["skills"]) >= 1

    def test_parse_nonexistent_file(self, db_session) -> None:
        """Should raise FileNotFoundError for missing files."""
        with pytest.raises(FileNotFoundError):
            parse_resume("/fake/path/resume.pdf", session=db_session)

    def test_parse_empty_pdf(self, db_session, empty_pdf: Path) -> None:
        """Should raise ValueError for PDF with no text."""
        with pytest.raises(ValueError):
            parse_resume(str(empty_pdf), session=db_session)
