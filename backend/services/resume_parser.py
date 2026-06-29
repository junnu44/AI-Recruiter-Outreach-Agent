"""
Resume Parser Service - Extract structured data from PDF resumes.

Provides:
- extract_text(): Extract raw text from a PDF resume.
- extract_skills(): Identify skills from resume text.
- extract_projects(): Identify projects from resume text.
- extract_education(): Identify education entries from resume text.
- extract_experience(): Identify work experience entries from resume text.
- save_resume_profile(): Persist parsed resume data to the database.
- parse_resume(): High-level entry point for the full pipeline.

Section detection uses regex to match common resume headers.
All business logic lives here — UI code should only call these functions (Rule 10).
"""

import json
import re
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import pdfplumber
from sqlalchemy.orm import Session

from backend.database.session import get_db_session
from backend.models.resume_profile import ResumeProfile
from backend.utils.logger import get_logger

logger = get_logger(__name__)


# =============================================
# Section Header Patterns
# =============================================
# Each pattern is a tuple of (section_name, compiled_regex).
# Order matters — first match wins for each line.

SECTION_PATTERNS: List[Tuple[str, re.Pattern]] = [
    ("skills", re.compile(
        r"^\s*(technical\s+skills|skills|core\s+competencies|competencies|"
        r"technologies|tech\s+stack|tools\s*(?:&|and)?\s*technologies|"
        r"programming\s+languages|languages\s*(?:&|and)?\s*tools)\s*[:\-]?\s*$",
        re.IGNORECASE,
    )),
    ("projects", re.compile(
        r"^\s*(projects|personal\s+projects|academic\s+projects|"
        r"key\s+projects|notable\s+projects|side\s+projects|"
        r"project\s+experience)\s*[:\-]?\s*$",
        re.IGNORECASE,
    )),
    ("education", re.compile(
        r"^\s*(education|academic\s+background|academic\s+qualifications|"
        r"educational\s+qualifications|degrees|certifications?\s*(?:&|and)?\s*education|"
        r"education\s*(?:&|and)?\s*certifications?)\s*[:\-]?\s*$",
        re.IGNORECASE,
    )),
    ("experience", re.compile(
        r"^\s*(experience|work\s+experience|professional\s+experience|"
        r"employment\s+history|work\s+history|career\s+history|"
        r"professional\s+background|relevant\s+experience)\s*[:\-]?\s*$",
        re.IGNORECASE,
    )),
]

# Headers that indicate we've left a section (for boundary detection)
ALL_SECTION_HEADERS = re.compile(
    r"^\s*(skills|technical\s+skills|core\s+competencies|competencies|"
    r"technologies|tech\s+stack|tools|programming\s+languages|"
    r"projects|personal\s+projects|academic\s+projects|key\s+projects|"
    r"project\s+experience|"
    r"education|academic\s+background|academic\s+qualifications|"
    r"educational\s+qualifications|degrees|certifications?|"
    r"experience|work\s+experience|professional\s+experience|"
    r"employment\s+history|work\s+history|career\s+history|"
    r"professional\s+background|relevant\s+experience|"
    r"summary|objective|profile|about\s+me|"
    r"awards|honors|publications|references|interests|hobbies|"
    r"achievements|volunteer|activities|languages|"
    r"contact\s+information|personal\s+information)\s*[:\-]?\s*$",
    re.IGNORECASE,
)


def extract_text(file_path: str) -> str:
    """
    Extract raw text from a PDF resume file.

    Concatenates text from all pages with newline separators.

    Args:
        file_path: Path to the PDF resume file.

    Returns:
        Extracted text as a single string.

    Raises:
        FileNotFoundError: If the file does not exist.
        ValueError: If the file is empty or text extraction fails.
    """
    path = Path(file_path)
    if not path.exists():
        logger.error("Resume file not found: %s", file_path)
        raise FileNotFoundError(f"Resume file not found: {file_path}")

    try:
        logger.info("Extracting text from resume: %s", file_path)
        pages_text: List[str] = []

        with pdfplumber.open(path) as pdf:
            if len(pdf.pages) == 0:
                raise ValueError(f"PDF has no pages: {file_path}")

            for page_num, page in enumerate(pdf.pages):
                text = page.extract_text()
                if text:
                    pages_text.append(text)
                    logger.debug(
                        "Page %d: extracted %d characters.",
                        page_num + 1,
                        len(text),
                    )

        full_text = "\n".join(pages_text)

        if not full_text.strip():
            logger.warning("No text extracted from resume: %s", file_path)
            raise ValueError(f"No text could be extracted from: {file_path}")

        logger.info(
            "Text extraction complete: %d pages, %d characters.",
            len(pages_text),
            len(full_text),
        )
        return full_text

    except (FileNotFoundError, ValueError):
        raise
    except Exception as exc:
        logger.error("Failed to extract text from '%s': %s", file_path, exc)
        raise ValueError(f"Failed to extract text from PDF: {exc}") from exc


def _identify_sections(text: str) -> Dict[str, List[str]]:
    """
    Split resume text into named sections based on header detection.

    Scans each line for known section headers using SECTION_PATTERNS.
    Content between headers is grouped under the matched section name.

    Args:
        text: Full resume text.

    Returns:
        Dict mapping section names to lists of content lines.
        Example: {"skills": ["Python, SQL, ...", ...], "education": [...]}
    """
    sections: Dict[str, List[str]] = {
        "skills": [],
        "projects": [],
        "education": [],
        "experience": [],
    }
    current_section: Optional[str] = None
    lines = text.split("\n")

    for line in lines:
        stripped = line.strip()
        if not stripped:
            continue

        # Check if this line is a section header
        matched_section = None
        for section_name, pattern in SECTION_PATTERNS:
            if pattern.match(stripped):
                matched_section = section_name
                break

        if matched_section:
            current_section = matched_section
            logger.debug("Section detected: '%s'", current_section)
            continue

        # Check if we hit a different section header not in our patterns
        if current_section and ALL_SECTION_HEADERS.match(stripped):
            current_section = None
            continue

        # Append content to current section
        if current_section and current_section in sections:
            sections[current_section].append(stripped)

    return sections


def extract_skills(text: str) -> List[str]:
    """
    Extract skills from resume text.

    Looks for a "Skills" section and splits by common delimiters
    (commas, pipes, bullets, semicolons). Falls back to line-by-line
    items if no delimiters are found.

    Args:
        text: Full resume text.

    Returns:
        List of individual skill strings, cleaned and deduplicated.

    Example:
        >>> extract_skills("Skills\\nPython, SQL, JavaScript\\nDocker, AWS")
        ['Python', 'SQL', 'JavaScript', 'Docker', 'AWS']
    """
    sections = _identify_sections(text)
    skill_lines = sections.get("skills", [])

    if not skill_lines:
        logger.debug("No skills section found in resume.")
        return []

    skills: List[str] = []
    for line in skill_lines:
        # Split by common delimiters
        items = re.split(r"[,|;•·▪▸►●○◦–—\-]\s*", line)
        for item in items:
            cleaned = item.strip().strip("•·▪▸►●○◦–— -")
            if cleaned and len(cleaned) > 1:
                skills.append(cleaned)

    # Deduplicate while preserving order
    seen = set()
    unique_skills = []
    for skill in skills:
        lower = skill.lower()
        if lower not in seen:
            seen.add(lower)
            unique_skills.append(skill)

    logger.info("Extracted %d skills.", len(unique_skills))
    return unique_skills


def extract_projects(text: str) -> List[str]:
    """
    Extract projects from resume text.

    Looks for a "Projects" section and returns each non-trivial line
    as a project entry. Project titles are typically on their own line,
    followed by description lines.

    Args:
        text: Full resume text.

    Returns:
        List of project description strings.
    """
    sections = _identify_sections(text)
    project_lines = sections.get("projects", [])

    if not project_lines:
        logger.debug("No projects section found in resume.")
        return []

    projects: List[str] = []
    for line in project_lines:
        cleaned = line.strip().strip("•·▪▸►●○◦–— -")
        if cleaned and len(cleaned) > 2:
            projects.append(cleaned)

    logger.info("Extracted %d project entries.", len(projects))
    return projects


def extract_education(text: str) -> List[str]:
    """
    Extract education entries from resume text.

    Looks for an "Education" section and returns each line as an
    education entry (e.g., degree, university, dates).

    Args:
        text: Full resume text.

    Returns:
        List of education entry strings.
    """
    sections = _identify_sections(text)
    edu_lines = sections.get("education", [])

    if not edu_lines:
        logger.debug("No education section found in resume.")
        return []

    education: List[str] = []
    for line in edu_lines:
        cleaned = line.strip().strip("•·▪▸►●○◦–— -")
        if cleaned and len(cleaned) > 2:
            education.append(cleaned)

    logger.info("Extracted %d education entries.", len(education))
    return education


def extract_experience(text: str) -> List[str]:
    """
    Extract work experience entries from resume text.

    Looks for an "Experience" section and returns each line as an
    experience entry (e.g., job title, company, responsibilities).

    Args:
        text: Full resume text.

    Returns:
        List of experience entry strings.
    """
    sections = _identify_sections(text)
    exp_lines = sections.get("experience", [])

    if not exp_lines:
        logger.debug("No experience section found in resume.")
        return []

    experience: List[str] = []
    for line in exp_lines:
        cleaned = line.strip().strip("•·▪▸►●○◦–— -")
        if cleaned and len(cleaned) > 2:
            experience.append(cleaned)

    logger.info("Extracted %d experience entries.", len(experience))
    return experience


def save_resume_profile(
    resume_name: str,
    parsed_text: str,
    skills: List[str],
    projects: List[str],
    education: List[str],
    experience: List[str],
    session: Optional[Session] = None,
) -> ResumeProfile:
    """
    Persist a parsed resume profile to the database.

    List fields are JSON-serialized before storage since SQLite
    uses TEXT columns for these fields.

    Args:
        resume_name: Original filename of the uploaded resume.
        parsed_text: Full extracted text from the resume.
        skills: List of extracted skills.
        projects: List of extracted projects.
        education: List of extracted education entries.
        experience: List of extracted experience entries.
        session: Optional SQLAlchemy session. If None, creates one
                 using the default context manager.

    Returns:
        The created ResumeProfile ORM instance.

    Raises:
        ValueError: If resume_name is empty.
        Exception: If a database error occurs.
    """
    if not resume_name or not resume_name.strip():
        raise ValueError("resume_name cannot be empty.")

    profile = ResumeProfile(
        resume_name=resume_name.strip(),
        parsed_text=parsed_text,
        skills=json.dumps(skills, ensure_ascii=False),
        projects=json.dumps(projects, ensure_ascii=False),
        education=json.dumps(education, ensure_ascii=False),
        experience=json.dumps(experience, ensure_ascii=False),
    )

    def _do_save(sess: Session) -> None:
        sess.add(profile)
        logger.info(
            "Resume profile saved: '%s' — skills=%d, projects=%d, "
            "education=%d, experience=%d",
            resume_name,
            len(skills),
            len(projects),
            len(education),
            len(experience),
        )

    try:
        if session is not None:
            _do_save(session)
            session.flush()  # Assign ID without committing (caller controls transaction)
        else:
            with get_db_session() as sess:
                _do_save(sess)
                sess.flush()
                sess.refresh(profile)
    except ValueError:
        raise
    except Exception as exc:
        logger.error("Failed to save resume profile '%s': %s", resume_name, exc)
        raise

    return profile


def parse_resume(
    file_path: str,
    session: Optional[Session] = None,
) -> Dict:
    """
    High-level function: extract text, parse sections, and save to DB.

    This is the main entry point that the UI layer should call.

    Args:
        file_path: Path to the PDF resume file.
        session: Optional SQLAlchemy session for testing.

    Returns:
        Dict with keys: resume_name, skills, projects, education,
        experience, profile_id, parsed_text_length.

    Raises:
        FileNotFoundError: If the file does not exist.
        ValueError: If text extraction or parsing fails.
    """
    path = Path(file_path)
    logger.info("Starting resume parse for: %s", file_path)

    # Step 1: Extract raw text
    parsed_text = extract_text(file_path)

    # Step 2: Extract structured sections
    skills = extract_skills(parsed_text)
    projects = extract_projects(parsed_text)
    education = extract_education(parsed_text)
    experience = extract_experience(parsed_text)

    # Step 3: Save to database
    profile = save_resume_profile(
        resume_name=path.name,
        parsed_text=parsed_text,
        skills=skills,
        projects=projects,
        education=education,
        experience=experience,
        session=session,
    )

    result = {
        "resume_name": path.name,
        "profile_id": profile.id,
        "parsed_text_length": len(parsed_text),
        "skills": skills,
        "projects": projects,
        "education": education,
        "experience": experience,
    }

    logger.info("Resume parse complete: %s", {k: v for k, v in result.items() if k != "skills"})
    return result
