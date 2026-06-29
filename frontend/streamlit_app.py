"""
AI Recruiter Outreach Agent - Streamlit Frontend Entry Point.

This is the main application file for the Streamlit user interface.
UI code is kept separate from business logic (Rule 10).
"""

import sys
from pathlib import Path

import streamlit as st

# Ensure the project root is on sys.path so backend imports work
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.config.settings import settings  # noqa: E402
from backend.utils.logger import get_logger  # noqa: E402

# Initialize logger
logger = get_logger(__name__)

# ----- Page Configuration -----
st.set_page_config(
    page_title=settings.APP_NAME,
    page_icon="🤖",
    layout="wide",
    initial_sidebar_state="expanded",
)


def main() -> None:
    """Main entry point for the Streamlit application."""

    # Ensure required directories exist
    settings.ensure_directories()
    logger.info("Application started — env=%s", settings.APP_ENV)

    # ----- Sidebar Navigation -----
    st.sidebar.title("🤖 AI Recruiter Agent")
    st.sidebar.markdown("---")

    page = st.sidebar.radio(
        "Navigate",
        options=[
            "📊 Dashboard",
            "👥 Recruiter List",
            "✉️ Email Review",
            "📤 Send Emails",
        ],
        index=0,
    )

    st.sidebar.markdown("---")
    st.sidebar.caption(f"Environment: {settings.APP_ENV}")
    st.sidebar.caption(f"Version: 0.1.0 (Phase 1)")

    # ----- Page Routing -----
    if page == "📊 Dashboard":
        _render_dashboard()
    elif page == "👥 Recruiter List":
        _render_recruiter_list()
    elif page == "✉️ Email Review":
        _render_email_review()
    elif page == "📤 Send Emails":
        _render_send_emails()


def _render_dashboard() -> None:
    """Render the Dashboard page (Screen 1 from PLAN.md)."""
    st.title("📊 Dashboard")
    st.markdown("Welcome to the **AI Recruiter Outreach Agent**.")
    st.markdown(
        "Upload recruiter data, parse your resume, and let AI craft "
        "personalized outreach emails — with full human approval before sending."
    )

    st.markdown("---")

    col1, col2, col3, col4 = st.columns(4)
    with col1:
        st.metric(label="Total Recruiters", value="0")
    with col2:
        st.metric(label="Emails Generated", value="0")
    with col3:
        st.metric(label="Emails Approved", value="0")
    with col4:
        st.metric(label="Emails Sent", value="0")

    st.markdown("---")

    st.subheader("🚀 Quick Actions")
    st.info(
        "⏳ Upload and email generation features will be available "
        "after Phase 3 (Recruiter Import) and Phase 4 (Resume Parser)."
    )


def _render_recruiter_list() -> None:
    """Render the Recruiter List page (Screen 2 from PLAN.md)."""
    st.title("👥 Recruiter List")
    st.info("⏳ Recruiter list will be available after Phase 3 — Recruiter Import Module.")


def _render_email_review() -> None:
    """Render the Email Review page (Screen 3 from PLAN.md)."""
    st.title("✉️ Email Review")
    st.info("⏳ Email review will be available after Phase 5 — AI Email Generator.")


def _render_send_emails() -> None:
    """Render the Send Emails page (Screen 4 from PLAN.md)."""
    st.title("📤 Send Emails")
    st.info("⏳ Email sending will be available after Phase 8 — Gmail Integration.")


if __name__ == "__main__":
    main()
