"""
Phase 1 Tests - Project setup validation.

Tests verify:
- Settings load correctly from environment.
- Logger initializes without errors.
- Required directories can be created.
- All backend packages are importable.
"""

import importlib
import logging
import sys
from pathlib import Path

import pytest

# Ensure project root is on sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


class TestSettings:
    """Tests for backend.config.settings module."""

    def test_settings_import(self) -> None:
        """Settings module should be importable."""
        from backend.config.settings import settings
        assert settings is not None

    def test_app_name_has_value(self) -> None:
        """APP_NAME should have a non-empty default value."""
        from backend.config.settings import settings
        assert settings.APP_NAME
        assert len(settings.APP_NAME) > 0

    def test_database_url_has_value(self) -> None:
        """DATABASE_URL should have a default SQLite value."""
        from backend.config.settings import settings
        assert settings.DATABASE_URL
        assert "sqlite" in settings.DATABASE_URL

    def test_email_batch_size_is_positive(self) -> None:
        """EMAIL_BATCH_SIZE should be a positive integer."""
        from backend.config.settings import settings
        assert isinstance(settings.EMAIL_BATCH_SIZE, int)
        assert settings.EMAIL_BATCH_SIZE > 0

    def test_email_delay_range_valid(self) -> None:
        """EMAIL_DELAY_MIN should be <= EMAIL_DELAY_MAX."""
        from backend.config.settings import settings
        assert settings.EMAIL_DELAY_MIN_SECONDS <= settings.EMAIL_DELAY_MAX_SECONDS

    def test_ensure_directories_creates_dirs(self, tmp_path: Path) -> None:
        """ensure_directories() should create all required directories."""
        from backend.config.settings import Settings

        # Temporarily override directory paths
        original_uploads = Settings.UPLOADS_DIR
        original_generated = Settings.GENERATED_EMAILS_DIR
        original_logs = Settings.LOGS_DIR
        original_tests = Settings.TESTS_DIR

        try:
            Settings.UPLOADS_DIR = tmp_path / "uploads"
            Settings.GENERATED_EMAILS_DIR = tmp_path / "generated_emails"
            Settings.LOGS_DIR = tmp_path / "logs"
            Settings.TESTS_DIR = tmp_path / "tests"

            Settings.ensure_directories()

            assert Settings.UPLOADS_DIR.exists()
            assert Settings.GENERATED_EMAILS_DIR.exists()
            assert Settings.LOGS_DIR.exists()
            assert Settings.TESTS_DIR.exists()
        finally:
            # Restore original paths
            Settings.UPLOADS_DIR = original_uploads
            Settings.GENERATED_EMAILS_DIR = original_generated
            Settings.LOGS_DIR = original_logs
            Settings.TESTS_DIR = original_tests

    def test_is_production_returns_bool(self) -> None:
        """is_production() should return a boolean."""
        from backend.config.settings import Settings
        assert isinstance(Settings.is_production(), bool)

    def test_is_debug_returns_bool(self) -> None:
        """is_debug() should return a boolean."""
        from backend.config.settings import Settings
        assert isinstance(Settings.is_debug(), bool)


class TestLogger:
    """Tests for backend.utils.logger module."""

    def test_get_logger_returns_logger(self) -> None:
        """get_logger() should return a logging.Logger instance."""
        from backend.utils.logger import get_logger
        logger = get_logger("test_module")
        assert isinstance(logger, logging.Logger)

    def test_get_logger_with_name(self) -> None:
        """Logger should use the provided name."""
        from backend.utils.logger import get_logger
        logger = get_logger("my_custom_logger")
        assert logger.name == "my_custom_logger"

    def test_logger_can_log_messages(self) -> None:
        """Logger should be able to log without errors."""
        from backend.utils.logger import get_logger
        logger = get_logger("test_logging")
        # Should not raise any exceptions
        logger.info("Test log message from Phase 1 tests")
        logger.warning("Test warning message")
        logger.debug("Test debug message")


class TestPackageImports:
    """Verify all backend packages are importable."""

    @pytest.mark.parametrize(
        "module_path",
        [
            "backend",
            "backend.api",
            "backend.services",
            "backend.database",
            "backend.models",
            "backend.utils",
            "backend.config",
            "backend.prompts",
        ],
    )
    def test_package_importable(self, module_path: str) -> None:
        """Each backend sub-package should be importable."""
        module = importlib.import_module(module_path)
        assert module is not None


class TestProjectStructure:
    """Verify the expected project directory structure exists."""

    def test_frontend_dir_exists(self) -> None:
        """frontend/ directory should exist."""
        assert (PROJECT_ROOT / "frontend").is_dir()

    def test_backend_dir_exists(self) -> None:
        """backend/ directory should exist."""
        assert (PROJECT_ROOT / "backend").is_dir()

    def test_uploads_dir_exists(self) -> None:
        """uploads/ directory should exist."""
        assert (PROJECT_ROOT / "uploads").is_dir()

    def test_generated_emails_dir_exists(self) -> None:
        """generated_emails/ directory should exist."""
        assert (PROJECT_ROOT / "generated_emails").is_dir()

    def test_logs_dir_exists(self) -> None:
        """logs/ directory should exist."""
        assert (PROJECT_ROOT / "logs").is_dir()

    def test_tests_dir_exists(self) -> None:
        """tests/ directory should exist."""
        assert (PROJECT_ROOT / "tests").is_dir()

    def test_docs_dir_exists(self) -> None:
        """docs/ directory should exist."""
        assert (PROJECT_ROOT / "docs").is_dir()

    def test_requirements_file_exists(self) -> None:
        """requirements.txt should exist."""
        assert (PROJECT_ROOT / "requirements.txt").is_file()

    def test_env_example_exists(self) -> None:
        """.env.example should exist."""
        assert (PROJECT_ROOT / ".env.example").is_file()

    def test_readme_exists(self) -> None:
        """README.md should exist."""
        assert (PROJECT_ROOT / "README.md").is_file()

    def test_streamlit_app_exists(self) -> None:
        """frontend/streamlit_app.py should exist."""
        assert (PROJECT_ROOT / "frontend" / "streamlit_app.py").is_file()
