# AI Recruiter Outreach Agent

An AI-powered application that helps job seekers reach out to recruiters at scale — with full human control over every email sent.

## Features

- **Recruiter Import** — Upload recruiter data from CSV, Excel, or PDF files.
- **Resume Parsing** — Extract skills, projects, education, and experience from PDF resumes.
- **AI Email Generation** — Generate personalized recruiter emails using Google Gemini.
- **Human Approval** — Every email must be reviewed and approved before sending.
- **Multi-Provider Sending** — Send emails via Gmail or Outlook with OAuth authentication.
- **Activity Tracking** — Full logging and dashboard metrics for all email activity.

## Tech Stack

| Layer     | Technology                  |
|-----------|-----------------------------|
| Frontend  | Streamlit                   |
| Backend   | FastAPI + Uvicorn           |
| Database  | SQLite (MVP) + SQLAlchemy   |
| AI        | Google Gemini API           |
| Email     | Gmail API, Microsoft Graph  |

## Quick Start

### 1. Clone and Install

```bash
git clone <repository-url>
cd ai-outreach-agent
pip install -r requirements.txt
```

### 2. Configure Environment

```bash
cp .env.example .env
# Edit .env with your actual API keys and secrets
```

### 3. Run the Application

```bash
streamlit run frontend/streamlit_app.py
```

## Project Structure

```
├── frontend/              # Streamlit UI
│   └── streamlit_app.py
├── backend/
│   ├── api/               # FastAPI endpoints
│   ├── services/          # Business logic
│   ├── database/          # DB connection & init
│   ├── models/            # SQLAlchemy models
│   ├── config/            # Settings & configuration
│   ├── prompts/           # AI prompt templates
│   └── utils/             # Shared utilities
├── uploads/               # Uploaded files
├── generated_emails/      # Generated email storage
├── logs/                  # Application logs
├── tests/                 # Unit & integration tests
├── docs/                  # Documentation
├── requirements.txt
├── .env.example
└── README.md
```

## Development Rules

- **No automatic email sending** — Every email requires explicit human approval.
- **Secrets in `.env` only** — Never hardcode API keys or tokens.
- **Centralized logging** — All modules use `backend.utils.logger.get_logger()`.

## License

Private — All rights reserved.
