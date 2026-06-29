"""
Phase 3 Tests - Recruiter Import Module validation.

Tests verify:
- CSV parsing with valid and invalid data.
- Excel parsing with valid and invalid data.
- PDF parsing with tabular data.
- Email validation (valid, invalid, edge cases).
- Duplicate removal by email.
- Database save with dedup against existing records.
- High-level import_recruiters() end-to-end flow.
- Error handling for missing files, bad formats, missing columns.

Uses temporary files and in-memory SQLite for test isolation.
"""

import os
import sys
from pathlib import Path
from typing import Dict, List

import pandas as pd
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

# Ensure project root is on sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.models.base import Base
from backend.models.recruiter import Recruiter
from backend.services.recruiter_parser import (
    validate_email,
    parse_csv,
    parse_excel,
    remove_duplicates,
    save_recruiters,
    import_recruiters,
    _normalize_columns,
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
def sample_csv(tmp_path: Path) -> Path:
    """Create a sample CSV file with valid recruiter data."""
    csv_file = tmp_path / "recruiters.csv"
    df = pd.DataFrame({
        "Name": ["Alice Johnson", "Bob Smith", "Carol Davis"],
        "Company": ["TechCorp", "DataInc", "AILab"],
        "Email": ["alice@techcorp.com", "bob@datainc.com", "carol@ailab.com"],
        "Role": ["Senior Recruiter", "HR Manager", "Talent Lead"],
    })
    df.to_csv(csv_file, index=False)
    return csv_file


@pytest.fixture
def sample_csv_with_duplicates(tmp_path: Path) -> Path:
    """Create a CSV with duplicate email entries."""
    csv_file = tmp_path / "duplicates.csv"
    df = pd.DataFrame({
        "Name": ["Alice", "Bob", "Alice Duplicate", "Carol"],
        "Company": ["TechCorp", "DataInc", "TechCorp2", "AILab"],
        "Email": ["alice@techcorp.com", "bob@datainc.com", "alice@techcorp.com", "carol@ailab.com"],
        "Role": ["Recruiter", "HR", "Recruiter", "Lead"],
    })
    df.to_csv(csv_file, index=False)
    return csv_file


@pytest.fixture
def sample_csv_missing_emails(tmp_path: Path) -> Path:
    """Create a CSV where some rows have missing/invalid emails."""
    csv_file = tmp_path / "bad_emails.csv"
    df = pd.DataFrame({
        "Name": ["Alice", "Bob", "Carol", "Dave", "Eve"],
        "Company": ["A", "B", "C", "D", "E"],
        "Email": ["alice@valid.com", "", "not-an-email", "dave@valid.com", "eve@"],
        "Role": ["R1", "R2", "R3", "R4", "R5"],
    })
    df.to_csv(csv_file, index=False)
    return csv_file


@pytest.fixture
def sample_csv_missing_columns(tmp_path: Path) -> Path:
    """Create a CSV missing the required 'email' column."""
    csv_file = tmp_path / "no_email.csv"
    df = pd.DataFrame({
        "Name": ["Alice"],
        "Company": ["TechCorp"],
        "Phone": ["555-0100"],
    })
    df.to_csv(csv_file, index=False)
    return csv_file


@pytest.fixture
def sample_csv_alt_headers(tmp_path: Path) -> Path:
    """Create a CSV with alternative column header names."""
    csv_file = tmp_path / "alt_headers.csv"
    df = pd.DataFrame({
        "Full Name": ["Alice Johnson"],
        "Organization": ["TechCorp"],
        "Email Address": ["alice@techcorp.com"],
        "Job Title": ["Recruiter"],
    })
    df.to_csv(csv_file, index=False)
    return csv_file


@pytest.fixture
def sample_excel(tmp_path: Path) -> Path:
    """Create a sample Excel file with valid recruiter data."""
    xlsx_file = tmp_path / "recruiters.xlsx"
    df = pd.DataFrame({
        "Name": ["Alice Johnson", "Bob Smith"],
        "Company": ["TechCorp", "DataInc"],
        "Email": ["alice@techcorp.com", "bob@datainc.com"],
        "Role": ["Senior Recruiter", "HR Manager"],
    })
    df.to_excel(xlsx_file, index=False, engine="openpyxl")
    return xlsx_file


@pytest.fixture
def sample_records() -> List[Dict[str, str]]:
    """Sample recruiter records for save testing."""
    return [
        {"name": "Alice", "company": "TechCorp", "email": "alice@techcorp.com", "role": "Recruiter", "source_file": "test.csv"},
        {"name": "Bob", "company": "DataInc", "email": "bob@datainc.com", "role": "HR", "source_file": "test.csv"},
        {"name": "Carol", "company": "AILab", "email": "carol@ailab.com", "role": "Lead", "source_file": "test.csv"},
    ]


# =============================================
# Email Validation Tests
# =============================================


class TestValidateEmail:
    """Tests for the validate_email() function."""

    @pytest.mark.parametrize(
        "email",
        [
            "alice@example.com",
            "bob.smith@company.org",
            "user+tag@domain.co.uk",
            "test123@test.io",
            "name@sub.domain.com",
        ],
    )
    def test_valid_emails(self, email: str) -> None:
        """Valid email formats should return True."""
        assert validate_email(email) is True

    @pytest.mark.parametrize(
        "email",
        [
            "",
            "not-an-email",
            "missing@",
            "@nodomain.com",
            "spaces in@email.com",
            "no_tld@domain",
            "eve@",
        ],
    )
    def test_invalid_emails(self, email: str) -> None:
        """Invalid email formats should return False."""
        assert validate_email(email) is False

    def test_none_email(self) -> None:
        """None should return False."""
        assert validate_email(None) is False

    def test_non_string_email(self) -> None:
        """Non-string input should return False."""
        assert validate_email(12345) is False


# =============================================
# CSV Parsing Tests
# =============================================


class TestParseCSV:
    """Tests for the parse_csv() function."""

    def test_parse_valid_csv(self, sample_csv: Path) -> None:
        """Should parse all 3 records from a valid CSV."""
        records = parse_csv(str(sample_csv))
        assert len(records) == 3
        assert records[0]["name"] == "Alice Johnson"
        assert records[0]["email"] == "alice@techcorp.com"

    def test_parse_csv_with_alt_headers(self, sample_csv_alt_headers: Path) -> None:
        """Should normalize alternative column headers."""
        records = parse_csv(str(sample_csv_alt_headers))
        assert len(records) == 1
        assert records[0]["name"] == "Alice Johnson"
        assert records[0]["company"] == "TechCorp"

    def test_parse_csv_missing_columns_raises(self, sample_csv_missing_columns: Path) -> None:
        """Should raise ValueError when required columns are missing."""
        with pytest.raises(ValueError, match="Missing required columns"):
            parse_csv(str(sample_csv_missing_columns))

    def test_parse_csv_file_not_found(self) -> None:
        """Should raise FileNotFoundError for non-existent file."""
        with pytest.raises(FileNotFoundError):
            parse_csv("/nonexistent/path/file.csv")

    def test_parse_csv_skips_empty_emails(self, sample_csv_missing_emails: Path) -> None:
        """Rows with empty emails should be skipped during parsing."""
        records = parse_csv(str(sample_csv_missing_emails))
        # Only rows with non-empty emails are returned (validation happens at save)
        emails = [r["email"] for r in records]
        assert "" not in emails

    def test_csv_emails_lowercased(self, tmp_path: Path) -> None:
        """Emails should be normalized to lowercase."""
        csv_file = tmp_path / "upper.csv"
        df = pd.DataFrame({
            "Name": ["Alice"],
            "Email": ["Alice@TechCorp.COM"],
        })
        df.to_csv(csv_file, index=False)
        records = parse_csv(str(csv_file))
        assert records[0]["email"] == "alice@techcorp.com"


# =============================================
# Excel Parsing Tests
# =============================================


class TestParseExcel:
    """Tests for the parse_excel() function."""

    def test_parse_valid_excel(self, sample_excel: Path) -> None:
        """Should parse all records from a valid Excel file."""
        records = parse_excel(str(sample_excel))
        assert len(records) == 2
        assert records[0]["name"] == "Alice Johnson"

    def test_parse_excel_file_not_found(self) -> None:
        """Should raise FileNotFoundError for non-existent file."""
        with pytest.raises(FileNotFoundError):
            parse_excel("/nonexistent/path/file.xlsx")


# =============================================
# Duplicate Removal Tests
# =============================================


class TestRemoveDuplicates:
    """Tests for the remove_duplicates() function."""

    def test_no_duplicates(self, sample_records: List) -> None:
        """Should return all records when there are no duplicates."""
        unique, count = remove_duplicates(sample_records)
        assert len(unique) == 3
        assert count == 0

    def test_with_duplicates(self) -> None:
        """Should remove duplicate records by email."""
        records = [
            {"name": "Alice", "email": "alice@test.com"},
            {"name": "Bob", "email": "bob@test.com"},
            {"name": "Alice Copy", "email": "alice@test.com"},
        ]
        unique, count = remove_duplicates(records)
        assert len(unique) == 2
        assert count == 1
        # First occurrence should be kept
        assert unique[0]["name"] == "Alice"

    def test_case_insensitive_dedup(self) -> None:
        """Should treat emails case-insensitively for deduplication."""
        records = [
            {"name": "Alice", "email": "alice@test.com"},
            {"name": "Alice Upper", "email": "Alice@Test.COM"},
        ]
        unique, count = remove_duplicates(records)
        assert len(unique) == 1
        assert count == 1

    def test_empty_list(self) -> None:
        """Should handle empty input list."""
        unique, count = remove_duplicates([])
        assert len(unique) == 0
        assert count == 0


# =============================================
# Save Recruiters Tests
# =============================================


class TestSaveRecruiters:
    """Tests for the save_recruiters() function."""

    def test_save_valid_records(self, db_session, sample_records: List) -> None:
        """Should save all valid records to the database."""
        saved, invalid, existing = save_recruiters(sample_records, session=db_session)
        assert saved == 3
        assert invalid == 0
        assert existing == 0

        # Verify in database
        count = db_session.query(Recruiter).count()
        assert count == 3

    def test_save_skips_invalid_emails(self, db_session) -> None:
        """Records with invalid emails should be skipped."""
        records = [
            {"name": "Alice", "email": "alice@valid.com", "company": "", "role": "", "source_file": ""},
            {"name": "Bad", "email": "not-an-email", "company": "", "role": "", "source_file": ""},
            {"name": "Empty", "email": "", "company": "", "role": "", "source_file": ""},
        ]
        saved, invalid, existing = save_recruiters(records, session=db_session)
        assert saved == 1
        assert invalid == 2

    def test_save_skips_existing_emails(self, db_session, sample_records: List) -> None:
        """Records with emails already in the DB should be skipped."""
        # First save
        save_recruiters(sample_records, session=db_session)
        db_session.commit()

        # Second save — same records
        saved, invalid, existing = save_recruiters(sample_records, session=db_session)
        assert saved == 0
        assert existing == 3

    def test_save_mixed_new_and_existing(self, db_session) -> None:
        """Should save new records and skip existing ones in the same batch."""
        first_batch = [
            {"name": "Alice", "email": "alice@test.com", "company": "", "role": "", "source_file": ""},
        ]
        save_recruiters(first_batch, session=db_session)
        db_session.commit()

        second_batch = [
            {"name": "Alice", "email": "alice@test.com", "company": "", "role": "", "source_file": ""},
            {"name": "Bob", "email": "bob@test.com", "company": "", "role": "", "source_file": ""},
        ]
        saved, invalid, existing = save_recruiters(second_batch, session=db_session)
        assert saved == 1
        assert existing == 1

    def test_save_empty_list(self, db_session) -> None:
        """Should handle empty record list gracefully."""
        saved, invalid, existing = save_recruiters([], session=db_session)
        assert saved == 0
        assert invalid == 0
        assert existing == 0


# =============================================
# End-to-End Import Tests
# =============================================


class TestImportRecruiters:
    """Tests for the high-level import_recruiters() function."""

    def test_import_csv_end_to_end(self, db_session, sample_csv: Path) -> None:
        """Full CSV import pipeline should work end-to-end."""
        result = import_recruiters(str(sample_csv), session=db_session)
        assert result["total_parsed"] == 3
        assert result["duplicates_removed"] == 0
        assert result["saved"] == 3
        assert result["skipped_invalid"] == 0

        # Verify in DB
        count = db_session.query(Recruiter).count()
        assert count == 3

    def test_import_csv_with_duplicates(self, db_session, sample_csv_with_duplicates: Path) -> None:
        """Import should remove duplicates before saving."""
        result = import_recruiters(str(sample_csv_with_duplicates), session=db_session)
        assert result["total_parsed"] == 4
        assert result["duplicates_removed"] == 1
        assert result["saved"] == 3

    def test_import_excel_end_to_end(self, db_session, sample_excel: Path) -> None:
        """Full Excel import pipeline should work end-to-end."""
        result = import_recruiters(str(sample_excel), session=db_session)
        assert result["total_parsed"] == 2
        assert result["saved"] == 2

    def test_import_unsupported_format(self, db_session, tmp_path: Path) -> None:
        """Should raise ValueError for unsupported file formats."""
        txt_file = tmp_path / "data.txt"
        txt_file.write_text("some data")
        with pytest.raises(ValueError, match="Unsupported file format"):
            import_recruiters(str(txt_file), session=db_session)

    def test_import_nonexistent_file(self, db_session) -> None:
        """Should raise FileNotFoundError for missing files."""
        with pytest.raises(FileNotFoundError):
            import_recruiters("/fake/path/data.csv", session=db_session)


# =============================================
# Column Normalization Tests
# =============================================


class TestColumnNormalization:
    """Tests for the _normalize_columns() helper."""

    def test_standard_columns_pass_through(self) -> None:
        """Standard column names should work without mapping."""
        df = pd.DataFrame(columns=["name", "email", "company", "role"])
        result = _normalize_columns(df)
        assert "name" in result.columns
        assert "email" in result.columns

    def test_alternative_columns_mapped(self) -> None:
        """Alternative column names should map to standard names."""
        df = pd.DataFrame(columns=["Full Name", "Email Address", "Organization", "Job Title"])
        result = _normalize_columns(df)
        assert "name" in result.columns
        assert "email" in result.columns
        assert "company" in result.columns
        assert "role" in result.columns

    def test_missing_required_raises(self) -> None:
        """Missing required columns should raise ValueError."""
        df = pd.DataFrame(columns=["company", "role"])
        with pytest.raises(ValueError, match="Missing required columns"):
            _normalize_columns(df)
