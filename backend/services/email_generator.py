"""
Email Generator Service - Generate personalized recruiter emails using Gemini AI.

Provides:
- generate_email(): Generate a single personalized email for a recruiter.
- generate_emails_batch(): Generate emails for multiple recruiters.
- regenerate_email(): Regenerate an email with user feedback.
- _call_gemini(): Internal function that calls the Gemini API.
- _parse_ai_response(): Parse JSON response from Gemini.

Uses prompt templates from backend/prompts/ (Rule 11).
Saves generated emails to DB with status 'pending' (Rule 12 — no auto-send).
"""

import json
from typing import Any, Callable, Dict, List, Optional, Tuple

import google.generativeai as genai
from sqlalchemy.orm import Session

from backend.config.settings import settings
from backend.database.session import get_db_session
from backend.models.generated_email import EmailStatus, GeneratedEmail
from backend.models.recruiter import Recruiter
from backend.models.resume_profile import ResumeProfile
from backend.prompts.email_prompts import (
    RECRUITER_EMAIL_REGENERATE_PROMPT,
    RECRUITER_EMAIL_SYSTEM_PROMPT,
    RECRUITER_EMAIL_USER_PROMPT,
)
from backend.utils.logger import get_logger

logger = get_logger(__name__)

# Default Gemini model
DEFAULT_MODEL = "gemini-2.0-flash"


def _configure_gemini() -> None:
    """
    Configure the Gemini API with the API key from settings.

    Raises:
        ValueError: If the GEMINI_API_KEY is not set.
    """
    api_key = settings.GEMINI_API_KEY
    if not api_key or api_key == "your_gemini_api_key_here":
        raise ValueError(
            "GEMINI_API_KEY is not configured. "
            "Please set it in your .env file."
        )
    genai.configure(api_key=api_key)
    logger.debug("Gemini API configured.")


def _build_resume_context(resume_profile: Dict[str, Any]) -> Dict[str, str]:
    """
    Build formatted resume context strings for the prompt template.

    Handles both raw dicts and JSON-serialized strings from the DB.

    Args:
        resume_profile: Dict with keys: skills, projects, education, experience.

    Returns:
        Dict with formatted string values for each field.
    """
    def _format_list(data: Any) -> str:
        """Convert a field to a comma-separated string."""
        if isinstance(data, str):
            try:
                data = json.loads(data)
            except (json.JSONDecodeError, TypeError):
                return data if data else "Not provided"
        if isinstance(data, list):
            return ", ".join(str(item) for item in data) if data else "Not provided"
        return str(data) if data else "Not provided"

    return {
        "skills": _format_list(resume_profile.get("skills", [])),
        "projects": _format_list(resume_profile.get("projects", [])),
        "education": _format_list(resume_profile.get("education", [])),
        "experience": _format_list(resume_profile.get("experience", [])),
    }


def _call_gemini(
    prompt: str,
    system_prompt: str = RECRUITER_EMAIL_SYSTEM_PROMPT,
    model_name: str = DEFAULT_MODEL,
) -> str:
    """
    Call the Gemini API and return the text response.

    Args:
        prompt: The user prompt to send.
        system_prompt: System instruction for the AI persona.
        model_name: Gemini model to use.

    Returns:
        Raw text response from Gemini.

    Raises:
        ValueError: If API key is not configured.
        Exception: If the API call fails.
    """
    _configure_gemini()

    try:
        model = genai.GenerativeModel(
            model_name=model_name,
            system_instruction=system_prompt,
        )

        logger.info("Calling Gemini API (model=%s)...", model_name)
        response = model.generate_content(prompt)

        if not response or not response.text:
            raise ValueError("Gemini returned an empty response.")

        logger.debug("Gemini response received: %d characters.", len(response.text))
        return response.text

    except Exception as exc:
        logger.error("Gemini API call failed: %s", exc)
        raise


def _parse_ai_response(response_text: str) -> Dict[str, str]:
    """
    Parse the AI response into a subject/body dict.

    Handles cases where the response includes markdown code fences
    or extra whitespace around the JSON.

    Args:
        response_text: Raw text response from Gemini.

    Returns:
        Dict with keys 'subject' and 'body'.

    Raises:
        ValueError: If the response cannot be parsed as valid JSON
                    with required keys.
    """
    # Strip markdown code fences if present
    cleaned = response_text.strip()
    if cleaned.startswith("```"):
        # Remove opening fence (```json or ```)
        first_newline = cleaned.index("\n")
        cleaned = cleaned[first_newline + 1:]
    if cleaned.endswith("```"):
        cleaned = cleaned[:-3]
    cleaned = cleaned.strip()

    try:
        parsed = json.loads(cleaned)
    except json.JSONDecodeError as exc:
        logger.error("Failed to parse AI response as JSON: %s", exc)
        logger.debug("Raw response: %s", response_text[:500])
        raise ValueError(
            f"AI response is not valid JSON. Response: {response_text[:200]}..."
        ) from exc

    # Validate required keys
    if "subject" not in parsed or "body" not in parsed:
        raise ValueError(
            f"AI response missing required keys 'subject' and/or 'body'. "
            f"Got keys: {list(parsed.keys())}"
        )

    subject = str(parsed["subject"]).strip()
    body = str(parsed["body"]).strip()

    if not subject:
        raise ValueError("AI generated an empty subject line.")
    if not body:
        raise ValueError("AI generated an empty email body.")

    return {"subject": subject, "body": body}


def generate_email(
    recruiter_name: str,
    company: str,
    target_role: str,
    resume_profile: Dict[str, Any],
    recruiter_role: str = "",
    recruiter_id: Optional[int] = None,
    session: Optional[Session] = None,
    ai_caller: Optional[Callable] = None,
) -> Dict[str, Any]:
    """
    Generate a single personalized email for a recruiter.

    This is the primary generation function. It builds the prompt,
    calls Gemini, parses the response, and optionally saves to the DB.

    Args:
        recruiter_name: The recruiter's name.
        company: The recruiter's company.
        target_role: The job role the user is targeting.
        resume_profile: Dict with skills, projects, education, experience.
        recruiter_role: The recruiter's job title (optional).
        recruiter_id: Database ID of the recruiter (for DB save).
        session: Optional SQLAlchemy session.
        ai_caller: Optional callable to override _call_gemini (for testing).

    Returns:
        Dict with keys: subject, body, recruiter_name, company, status,
        and optionally email_id if saved to DB.

    Raises:
        ValueError: If AI generation or parsing fails.
    """
    logger.info(
        "Generating email for recruiter='%s', company='%s', role='%s'",
        recruiter_name,
        company,
        target_role,
    )

    # Build resume context
    context = _build_resume_context(resume_profile)

    # Build prompt from template
    prompt = RECRUITER_EMAIL_USER_PROMPT.format(
        recruiter_name=recruiter_name,
        company=company or "Not specified",
        recruiter_role=recruiter_role or "Recruiter",
        target_role=target_role,
        skills=context["skills"],
        projects=context["projects"],
        education=context["education"],
        experience=context["experience"],
    )

    # Call AI (allow override for testing)
    caller = ai_caller or _call_gemini
    raw_response = caller(prompt)

    # Parse response
    email_data = _parse_ai_response(raw_response)

    result: Dict[str, Any] = {
        "subject": email_data["subject"],
        "body": email_data["body"],
        "recruiter_name": recruiter_name,
        "company": company,
        "status": EmailStatus.PENDING.value,
    }

    # Save to database if recruiter_id is provided
    if recruiter_id is not None:
        generated_email = _save_generated_email(
            recruiter_id=recruiter_id,
            subject=email_data["subject"],
            body=email_data["body"],
            session=session,
        )
        result["email_id"] = generated_email.id

    logger.info(
        "Email generated — subject='%s', recruiter='%s'",
        email_data["subject"][:50],
        recruiter_name,
    )
    return result


def generate_emails_batch(
    recruiters: List[Dict[str, Any]],
    target_role: str,
    resume_profile: Dict[str, Any],
    session: Optional[Session] = None,
    ai_caller: Optional[Callable] = None,
) -> Dict[str, Any]:
    """
    Generate emails for multiple recruiters.

    Processes sequentially to respect API rate limits.
    Continues on failure for individual recruiters.

    Args:
        recruiters: List of dicts with keys: id, name, company, role.
        target_role: The job role the user is targeting.
        resume_profile: Dict with skills, projects, education, experience.
        session: Optional SQLAlchemy session.
        ai_caller: Optional callable to override _call_gemini (for testing).

    Returns:
        Dict with keys: total, successful, failed, results, errors.
    """
    logger.info("Starting batch email generation for %d recruiters.", len(recruiters))

    results: List[Dict[str, Any]] = []
    errors: List[Dict[str, str]] = []

    for recruiter in recruiters:
        try:
            result = generate_email(
                recruiter_name=recruiter.get("name", ""),
                company=recruiter.get("company", ""),
                target_role=target_role,
                resume_profile=resume_profile,
                recruiter_role=recruiter.get("role", ""),
                recruiter_id=recruiter.get("id"),
                session=session,
                ai_caller=ai_caller,
            )
            results.append(result)
        except Exception as exc:
            error_entry = {
                "recruiter_name": recruiter.get("name", "Unknown"),
                "error": str(exc),
            }
            errors.append(error_entry)
            logger.error(
                "Failed to generate email for '%s': %s",
                recruiter.get("name"),
                exc,
            )

    summary = {
        "total": len(recruiters),
        "successful": len(results),
        "failed": len(errors),
        "results": results,
        "errors": errors,
    }

    logger.info(
        "Batch generation complete: %d/%d successful, %d failed.",
        len(results),
        len(recruiters),
        len(errors),
    )
    return summary


def regenerate_email(
    original_subject: str,
    original_body: str,
    recruiter_name: str,
    company: str,
    target_role: str,
    resume_profile: Dict[str, Any],
    feedback: str = "Make it better",
    recruiter_id: Optional[int] = None,
    session: Optional[Session] = None,
    ai_caller: Optional[Callable] = None,
) -> Dict[str, Any]:
    """
    Regenerate an email with user feedback.

    Used when the user selects "Regenerate" in the approval workflow.

    Args:
        original_subject: The original email subject.
        original_body: The original email body.
        recruiter_name: The recruiter's name.
        company: The recruiter's company.
        target_role: The target job role.
        resume_profile: Dict with skills, projects, education, experience.
        feedback: User feedback for regeneration.
        recruiter_id: Database ID of the recruiter.
        session: Optional SQLAlchemy session.
        ai_caller: Optional callable to override _call_gemini (for testing).

    Returns:
        Dict with keys: subject, body, recruiter_name, company, status.
    """
    logger.info("Regenerating email for recruiter='%s' with feedback.", recruiter_name)

    context = _build_resume_context(resume_profile)

    prompt = RECRUITER_EMAIL_REGENERATE_PROMPT.format(
        original_subject=original_subject,
        original_body=original_body,
        recruiter_name=recruiter_name,
        company=company or "Not specified",
        target_role=target_role,
        skills=context["skills"],
        feedback=feedback,
    )

    caller = ai_caller or _call_gemini
    raw_response = caller(prompt)
    email_data = _parse_ai_response(raw_response)

    result: Dict[str, Any] = {
        "subject": email_data["subject"],
        "body": email_data["body"],
        "recruiter_name": recruiter_name,
        "company": company,
        "status": EmailStatus.PENDING.value,
    }

    if recruiter_id is not None:
        generated_email = _save_generated_email(
            recruiter_id=recruiter_id,
            subject=email_data["subject"],
            body=email_data["body"],
            session=session,
        )
        result["email_id"] = generated_email.id

    logger.info("Email regenerated for recruiter='%s'.", recruiter_name)
    return result


def _save_generated_email(
    recruiter_id: int,
    subject: str,
    body: str,
    session: Optional[Session] = None,
) -> GeneratedEmail:
    """
    Save a generated email to the database with status 'pending'.

    Args:
        recruiter_id: ID of the target recruiter.
        subject: Email subject line.
        body: Email body text.
        session: Optional SQLAlchemy session.

    Returns:
        The created GeneratedEmail ORM instance.
    """
    email = GeneratedEmail(
        recruiter_id=recruiter_id,
        subject=subject,
        body=body,
        status=EmailStatus.PENDING,
    )

    def _do_save(sess: Session) -> None:
        sess.add(email)
        sess.flush()

    try:
        if session is not None:
            _do_save(session)
        else:
            with get_db_session() as sess:
                _do_save(sess)
                sess.refresh(email)

        logger.info(
            "Generated email saved — id=%s, recruiter_id=%d, status=pending",
            email.id,
            recruiter_id,
        )
    except Exception as exc:
        logger.error("Failed to save generated email: %s", exc)
        raise

    return email
