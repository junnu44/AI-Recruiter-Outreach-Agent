"""
Recruiter Parser Service - Import recruiter data from CSV, Excel, and PDF.

Provides:
- parse_csv(): Parse recruiter data from a CSV file.
- parse_excel(): Parse recruiter data from an Excel (.xlsx) file.
- parse_pdf(): Parse recruiter data from a PDF file.
- validate_email(): Validate a single email address.
- remove_duplicates(): Deduplicate recruiter records by email.
- save_recruiters(): Persist validated recruiters to the database.

All business logic lives here — UI code should only call these functions (Rule 10).
"""

import re
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import pandas as pd
import pdfplumber
from sqlalchemy.orm import Session

from backend.database.session import get_db_session
from backend.models.recruiter import Recruiter
from backend.utils.logger import get_logger

logger = get_logger(__name__)

# Regex pattern for email validation (RFC 5322 simplified)
EMAIL_REGEX = re.compile(
    r"^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$"
)

# Column name mappings — normalize various header names to our standard fields
COLUMN_MAPPINGS: Dict[str, str] = {
    # Name variations
    "name": "name",
    "full name": "name",
    "full_name": "name",
    "recruiter name": "name",
    "recruiter_name": "name",
    "contact name": "name",
    "contact_name": "name",
    # Company variations
    "company": "company",
    "company name": "company",
    "company_name": "company",
    "organization": "company",
    "org": "company",
    "employer": "company",
    # Email variations
    "email": "email",
    "email address": "email",
    "email_address": "email",
    "e-mail": "email",
    "mail": "email",
    "contact email": "email",
    "contact_email": "email",
    # Role variations
    "role": "role",
    "title": "role",
    "job title": "role",
    "job_title": "role",
    "position": "role",
    "designation": "role",
}

# Required columns in our normalized format
REQUIRED_COLUMNS = {"name", "email"}


def validate_email(email: str) -> bool:
    """
    Validate a single email address against RFC 5322 simplified pattern.

    Args:
        email: The email address string to validate.

    Returns:
        True if the email format is valid, False otherwise.

    Example:
        >>> validate_email("alice@example.com")
        True
        >>> validate_email("not-an-email")
        False
    """
    if not email or not isinstance(email, str):
        return False
    return bool(EMAIL_REGEX.match(email.strip()))


def _normalize_columns(df: pd.DataFrame) -> pd.DataFrame:
    """
    Normalize DataFrame column names to standard field names.

    Converts column headers to lowercase and maps them using
    COLUMN_MAPPINGS to handle variations like 'Full Name' → 'name'.

    Args:
        df: Raw DataFrame with original column names.

    Returns:
        DataFrame with normalized column names.

    Raises:
        ValueError: If required columns (name, email) are not found
                    after normalization.
    """
    # Lowercase and strip whitespace from column names
    df.columns = [str(col).strip().lower() for col in df.columns]

    # Map to standard names
    rename_map = {}
    for original_col in df.columns:
        normalized = COLUMN_MAPPINGS.get(original_col)
        if normalized:
            rename_map[original_col] = normalized

    df = df.rename(columns=rename_map)

    # Check required columns are present
    missing = REQUIRED_COLUMNS - set(df.columns)
    if missing:
        raise ValueError(
            f"Missing required columns after normalization: {missing}. "
            f"Available columns: {list(df.columns)}. "
            f"Supported column names: {list(COLUMN_MAPPINGS.keys())}"
        )

    return df


def _dataframe_to_records(df: pd.DataFrame, source_file: str) -> List[Dict[str, str]]:
    """
    Convert a normalized DataFrame into a list of recruiter record dicts.

    Strips whitespace from all string values, drops rows with
    missing/empty name or email, and attaches the source filename.

    Args:
        df: Normalized DataFrame with columns: name, email, company, role.
        source_file: Name of the uploaded file for tracking.

    Returns:
        List of dicts with keys: name, company, email, role, source_file.
    """
    records: List[Dict[str, str]] = []

    for _, row in df.iterrows():
        name = str(row.get("name", "")).strip() if pd.notna(row.get("name")) else ""
        email = str(row.get("email", "")).strip().lower() if pd.notna(row.get("email")) else ""
        company = str(row.get("company", "")).strip() if pd.notna(row.get("company")) else ""
        role = str(row.get("role", "")).strip() if pd.notna(row.get("role")) else ""

        # Skip rows missing name or email
        if not name or not email:
            logger.debug("Skipping row — missing name or email: name='%s', email='%s'", name, email)
            continue

        records.append({
            "name": name,
            "company": company,
            "email": email,
            "role": role,
            "source_file": source_file,
        })

    logger.info("Extracted %d raw records from '%s'.", len(records), source_file)
    return records


def parse_csv(file_path: str) -> List[Dict[str, str]]:
    """
    Parse recruiter data from a CSV file.

    Args:
        file_path: Path to the CSV file.

    Returns:
        List of recruiter record dicts.

    Raises:
        FileNotFoundError: If the file does not exist.
        ValueError: If required columns are missing.
        Exception: For CSV parsing errors.
    """
    path = Path(file_path)
    if not path.exists():
        logger.error("CSV file not found: %s", file_path)
        raise FileNotFoundError(f"CSV file not found: {file_path}")

    try:
        logger.info("Parsing CSV file: %s", file_path)
        df = pd.read_csv(path, dtype=str, keep_default_na=False)
        df = _normalize_columns(df)
        return _dataframe_to_records(df, source_file=path.name)
    except ValueError:
        raise
    except Exception as exc:
        logger.error("Failed to parse CSV file '%s': %s", file_path, exc)
        raise ValueError(f"Failed to parse CSV file: {exc}") from exc


def parse_excel(file_path: str) -> List[Dict[str, str]]:
    """
    Parse recruiter data from an Excel (.xlsx) file.

    Args:
        file_path: Path to the Excel file.

    Returns:
        List of recruiter record dicts.

    Raises:
        FileNotFoundError: If the file does not exist.
        ValueError: If required columns are missing.
        Exception: For Excel parsing errors.
    """
    path = Path(file_path)
    if not path.exists():
        logger.error("Excel file not found: %s", file_path)
        raise FileNotFoundError(f"Excel file not found: {file_path}")

    try:
        logger.info("Parsing Excel file: %s", file_path)
        df = pd.read_excel(path, engine="openpyxl", dtype=str, keep_default_na=False)
        df = _normalize_columns(df)
        return _dataframe_to_records(df, source_file=path.name)
    except ValueError:
        raise
    except Exception as exc:
        logger.error("Failed to parse Excel file '%s': %s", file_path, exc)
        raise ValueError(f"Failed to parse Excel file: {exc}") from exc


def parse_pdf(file_path: str) -> List[Dict[str, str]]:
    """
    Parse recruiter data from a PDF file containing tabular data.

    Uses pdfplumber to extract tables from all pages. The first row
    of the first table found is treated as headers.

    Args:
        file_path: Path to the PDF file.

    Returns:
        List of recruiter record dicts.

    Raises:
        FileNotFoundError: If the file does not exist.
        ValueError: If no tables are found or required columns are missing.
        Exception: For PDF parsing errors.
    """
    path = Path(file_path)
    if not path.exists():
        logger.error("PDF file not found: %s", file_path)
        raise FileNotFoundError(f"PDF file not found: {file_path}")

    try:
        logger.info("Parsing PDF file: %s", file_path)
        all_rows: List[List[str]] = []

        with pdfplumber.open(path) as pdf:
            for page_num, page in enumerate(pdf.pages):
                tables = page.extract_tables()
                if tables:
                    for table in tables:
                        if table:
                            all_rows.extend(table)
                    logger.debug("Page %d: extracted %d tables.", page_num + 1, len(tables))

        if not all_rows:
            logger.warning("No tables found in PDF: %s", file_path)
            raise ValueError(f"No tabular data found in PDF: {file_path}")

        # First row is headers, rest are data
        headers = [str(h).strip() if h else "" for h in all_rows[0]]
        data_rows = all_rows[1:]

        df = pd.DataFrame(data_rows, columns=headers)
        df = _normalize_columns(df)
        return _dataframe_to_records(df, source_file=path.name)
    except ValueError:
        raise
    except Exception as exc:
        logger.error("Failed to parse PDF file '%s': %s", file_path, exc)
        raise ValueError(f"Failed to parse PDF file: {exc}") from exc


def remove_duplicates(records: List[Dict[str, str]]) -> Tuple[List[Dict[str, str]], int]:
    """
    Remove duplicate recruiter records based on email (case-insensitive).

    Keeps the first occurrence of each email address.

    Args:
        records: List of recruiter record dicts.

    Returns:
        Tuple of (unique_records, duplicate_count).

    Example:
        >>> records = [{"name": "A", "email": "a@b.com"}, {"name": "B", "email": "a@b.com"}]
        >>> unique, dupes = remove_duplicates(records)
        >>> len(unique), dupes
        (1, 1)
    """
    seen_emails: set = set()
    unique_records: List[Dict[str, str]] = []
    duplicate_count = 0

    for record in records:
        email = record.get("email", "").strip().lower()
        if email in seen_emails:
            duplicate_count += 1
            logger.debug("Duplicate email removed: %s", email)
        else:
            seen_emails.add(email)
            unique_records.append(record)

    logger.info(
        "Deduplication complete: %d unique, %d duplicates removed.",
        len(unique_records),
        duplicate_count,
    )
    return unique_records, duplicate_count


def save_recruiters(
    records: List[Dict[str, str]],
    session: Optional[Session] = None,
) -> Tuple[int, int, int]:
    """
    Persist validated recruiter records to the database.

    Validates each email, skips invalid records, and avoids
    inserting recruiters whose email already exists in the DB.

    Args:
        records: List of recruiter record dicts.
        session: Optional SQLAlchemy session. If None, creates one
                 using the default context manager.

    Returns:
        Tuple of (saved_count, skipped_invalid, skipped_existing).

    Raises:
        Exception: If a database error occurs.
    """
    saved_count = 0
    skipped_invalid = 0
    skipped_existing = 0

    def _do_save(sess: Session) -> None:
        nonlocal saved_count, skipped_invalid, skipped_existing

        # Fetch existing emails in one query for efficiency (Rule 13 — scalability)
        existing_emails = {
            row[0]
            for row in sess.query(Recruiter.email).all()
        }

        for record in records:
            email = record.get("email", "").strip().lower()

            # Validate email format
            if not validate_email(email):
                skipped_invalid += 1
                logger.warning("Invalid email skipped: '%s'", email)
                continue

            # Skip if already in database
            if email in existing_emails:
                skipped_existing += 1
                logger.debug("Existing email skipped: '%s'", email)
                continue

            recruiter = Recruiter(
                name=record.get("name", ""),
                company=record.get("company", ""),
                email=email,
                role=record.get("role", ""),
                source_file=record.get("source_file", ""),
            )
            sess.add(recruiter)
            existing_emails.add(email)  # Prevent duplicates within the batch
            saved_count += 1

        logger.info(
            "Save complete: %d saved, %d invalid, %d existing.",
            saved_count,
            skipped_invalid,
            skipped_existing,
        )

    if session is not None:
        _do_save(session)
    else:
        with get_db_session() as sess:
            _do_save(sess)

    return saved_count, skipped_invalid, skipped_existing


def import_recruiters(
    file_path: str,
    session: Optional[Session] = None,
) -> Dict[str, int]:
    """
    High-level function: parse a file, validate, deduplicate, and save.

    This is the main entry point that the UI layer should call.

    Args:
        file_path: Path to the recruiter data file (CSV, XLSX, or PDF).
        session: Optional SQLAlchemy session for testing.

    Returns:
        Dict with keys: total_parsed, duplicates_removed, saved,
        skipped_invalid, skipped_existing.

    Raises:
        ValueError: If the file format is not supported.
        FileNotFoundError: If the file does not exist.
    """
    path = Path(file_path)
    suffix = path.suffix.lower()

    logger.info("Starting recruiter import from '%s' (format: %s)", file_path, suffix)

    # Parse based on file extension
    if suffix == ".csv":
        records = parse_csv(file_path)
    elif suffix in (".xlsx", ".xls"):
        records = parse_excel(file_path)
    elif suffix == ".pdf":
        records = parse_pdf(file_path)
    else:
        raise ValueError(
            f"Unsupported file format: '{suffix}'. "
            f"Supported formats: .csv, .xlsx, .pdf"
        )

    # Deduplicate
    unique_records, duplicate_count = remove_duplicates(records)

    # Save to database
    saved, skipped_invalid, skipped_existing = save_recruiters(
        unique_records, session=session
    )

    result = {
        "total_parsed": len(records),
        "duplicates_removed": duplicate_count,
        "saved": saved,
        "skipped_invalid": skipped_invalid,
        "skipped_existing": skipped_existing,
    }

    logger.info("Import complete: %s", result)
    return result
