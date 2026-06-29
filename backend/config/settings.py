"""
Application Settings - Centralized configuration management.

All configuration values are loaded from environment variables.
No secrets are hardcoded (Rule 15).
"""

import os
from pathlib import Path
from typing import Optional

from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()


class Settings:
    """
    Centralized application settings loaded from environment variables.

    Attributes:
        APP_NAME: Application display name.
        APP_ENV: Current environment (development, staging, production).
        APP_DEBUG: Debug mode flag.
        DATABASE_URL: SQLAlchemy database connection string.
        GEMINI_API_KEY: Google Gemini API key for email generation.
        GMAIL_CLIENT_ID: OAuth client ID for Gmail integration.
        GMAIL_CLIENT_SECRET: OAuth client secret for Gmail integration.
        GMAIL_REDIRECT_URI: OAuth redirect URI for Gmail.
        OUTLOOK_CLIENT_ID: OAuth client ID for Outlook integration.
        OUTLOOK_CLIENT_SECRET: OAuth client secret for Outlook integration.
        OUTLOOK_TENANT_ID: Microsoft tenant ID for Outlook.
        OUTLOOK_REDIRECT_URI: OAuth redirect URI for Outlook.
        EMAIL_BATCH_SIZE: Number of emails to send per batch.
        EMAIL_DELAY_MIN_SECONDS: Minimum delay between emails (seconds).
        EMAIL_DELAY_MAX_SECONDS: Maximum delay between emails (seconds).
        LOG_LEVEL: Logging level (DEBUG, INFO, WARNING, ERROR, CRITICAL).
        LOG_DIR: Directory for log files.
    """

    # ----- Project Paths -----
    BASE_DIR: Path = Path(__file__).resolve().parent.parent.parent
    UPLOADS_DIR: Path = BASE_DIR / "uploads"
    GENERATED_EMAILS_DIR: Path = BASE_DIR / "generated_emails"
    LOGS_DIR: Path = BASE_DIR / "logs"
    TESTS_DIR: Path = BASE_DIR / "tests"

    # ----- Application -----
    APP_NAME: str = os.getenv("APP_NAME", "AI Recruiter Outreach Agent")
    APP_ENV: str = os.getenv("APP_ENV", "development")
    APP_DEBUG: bool = os.getenv("APP_DEBUG", "true").lower() == "true"

    # ----- Database -----
    DATABASE_URL: str = os.getenv("DATABASE_URL", "sqlite:///database.db")

    # ----- Gemini AI -----
    GEMINI_API_KEY: Optional[str] = os.getenv("GEMINI_API_KEY")

    # ----- Gmail OAuth -----
    GMAIL_CLIENT_ID: Optional[str] = os.getenv("GMAIL_CLIENT_ID")
    GMAIL_CLIENT_SECRET: Optional[str] = os.getenv("GMAIL_CLIENT_SECRET")
    GMAIL_REDIRECT_URI: str = os.getenv("GMAIL_REDIRECT_URI", "http://localhost:8501")

    # ----- Outlook / Microsoft OAuth -----
    OUTLOOK_CLIENT_ID: Optional[str] = os.getenv("OUTLOOK_CLIENT_ID")
    OUTLOOK_CLIENT_SECRET: Optional[str] = os.getenv("OUTLOOK_CLIENT_SECRET")
    OUTLOOK_TENANT_ID: Optional[str] = os.getenv("OUTLOOK_TENANT_ID")
    OUTLOOK_REDIRECT_URI: str = os.getenv("OUTLOOK_REDIRECT_URI", "http://localhost:8501")

    # ----- Email Sending -----
    EMAIL_BATCH_SIZE: int = int(os.getenv("EMAIL_BATCH_SIZE", "25"))
    EMAIL_DELAY_MIN_SECONDS: int = int(os.getenv("EMAIL_DELAY_MIN_SECONDS", "2"))
    EMAIL_DELAY_MAX_SECONDS: int = int(os.getenv("EMAIL_DELAY_MAX_SECONDS", "5"))

    # ----- Logging -----
    LOG_LEVEL: str = os.getenv("LOG_LEVEL", "INFO")
    LOG_DIR: str = os.getenv("LOG_DIR", "logs")

    @classmethod
    def ensure_directories(cls) -> None:
        """Create all required directories if they do not exist."""
        directories = [
            cls.UPLOADS_DIR,
            cls.GENERATED_EMAILS_DIR,
            cls.LOGS_DIR,
            cls.TESTS_DIR,
        ]
        for directory in directories:
            directory.mkdir(parents=True, exist_ok=True)

    @classmethod
    def is_production(cls) -> bool:
        """Check if the application is running in production mode."""
        return cls.APP_ENV == "production"

    @classmethod
    def is_debug(cls) -> bool:
        """Check if debug mode is enabled."""
        return cls.APP_DEBUG


# Singleton-like access
settings = Settings()
