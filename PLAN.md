# AI Recruiter Outreach Agent - Implementation Plan

## Project Goal

Build an AI-powered recruiter outreach application that allows a user to:

1. Upload recruiter data (CSV, Excel, PDF).
2. Upload a resume.
3. Select a target role.
4. Generate personalized recruiter emails using AI.
5. Review and approve generated emails.
6. Send emails through Gmail or Outlook.
7. Track sent emails and maintain logs.

The system must prioritize human approval before sending any email.

---

# Phase 1 - Project Setup

## Objective

Create the initial project structure and environment.

### Tasks

Create the following structure:

```text
ai-outreach-agent/

├── frontend/
│   └── streamlit_app.py
│
├── backend/
│   ├── api/
│   ├── services/
│   ├── database/
│   ├── models/
│   ├── utils/
│   └── config/
│
├── uploads/
├── generated_emails/
├── logs/
├── tests/
├── docs/
│
├── requirements.txt
├── .env
├── README.md
└── IMPLEMENTATION_PLAN.md
```

### Install Dependencies

```bash
pip install streamlit fastapi uvicorn pandas openpyxl pdfplumber pymupdf
pip install sqlalchemy python-dotenv
pip install google-generativeai
pip install google-auth google-auth-oauthlib google-api-python-client
pip install msal requests
```

### Deliverable

Project runs successfully with:

```bash
streamlit run frontend/streamlit_app.py
```

---

# Phase 2 - Database Setup

## Objective

Create database models and storage layer.

### Database

Use SQLite for MVP.

Database file:

```text
database.db
```

### Tables

#### recruiters

```text
id
name
company
email
role
source_file
created_at
```

#### resume_profiles

```text
id
resume_name
parsed_text
skills
projects
education
experience
created_at
```

#### generated_emails

```text
id
recruiter_id
subject
body
status
created_at
```

Status values:

```text
pending
approved
sent
failed
skipped
```

#### email_logs

```text
id
generated_email_id
recipient
sent_time
provider
response
status
```

### Deliverable

Database initialization script works correctly.

---

# Phase 3 - Recruiter Import Module

## Objective

Import recruiter information from uploaded files.

### Supported Formats

* CSV
* XLSX
* PDF

### Required Fields

```text
Name
Company
Email
Role
```

### Tasks

Create:

```text
backend/services/recruiter_parser.py
```

Functions:

```python
parse_csv()
parse_excel()
parse_pdf()
validate_email()
remove_duplicates()
save_recruiters()
```

### Validation Rules

Reject:

* Missing email
* Invalid email format

Remove duplicates using:

```text
email
```

### Deliverable

Recruiters are stored successfully in database.

---

# Phase 4 - Resume Parser

## Objective

Extract meaningful information from uploaded resumes.

### Input

PDF Resume

### Create

```text
backend/services/resume_parser.py
```

### Functions

```python
extract_text()
extract_skills()
extract_projects()
extract_education()
extract_experience()
save_resume_profile()
```

### Output Structure

```json
{
  "skills": [],
  "projects": [],
  "education": [],
  "experience": []
}
```

### Deliverable

Resume information stored successfully.

---

# Phase 5 - AI Email Generator

## Objective

Generate personalized recruiter emails.

### Create

```text
backend/services/email_generator.py
```

### AI Provider

Gemini API

### Inputs

```json
{
  "recruiter_name": "",
  "company": "",
  "target_role": "",
  "resume_profile": {}
}
```

### Prompt Requirements

Generate:

* Subject line
* Professional email body
* Human-like language
* Maximum 150 words
* Mention relevant skills
* Mention relevant projects
* Mention target role
* Mention company name if available

### Output

```json
{
  "subject": "",
  "body": ""
}
```

### Deliverable

Email generation works successfully.

---

# Phase 6 - Approval Workflow

## Objective

Prevent automatic sending.

### Rules

Every generated email must be reviewed.

User actions:

```text
Approve
Edit
Regenerate
Skip
```

### Status Updates

```text
Generated -> Pending
Approve -> Approved
Skip -> Skipped
```

### Deliverable

Approval flow fully functional.

---

# Phase 7 - Streamlit User Interface

## Objective

Create MVP interface.

### Screen 1

Dashboard

Features:

```text
Upload Recruiter File
Upload Resume
Target Role Input
Generate Emails Button
```

### Screen 2

Recruiter List

Columns:

```text
Recruiter
Company
Email
Status
Actions
```

### Screen 3

Email Review

Display:

```text
Subject
Body
```

Actions:

```text
Approve
Edit
Regenerate
Skip
```

### Screen 4

Send Emails

Display:

```text
Total Approved
Total Pending
Total Sent
```

Button:

```text
Send Approved Emails
```

### Deliverable

All screens operational.

---

# Phase 8 - Gmail Integration

## Objective

Send approved emails using Gmail.

### Create

```text
backend/services/gmail_sender.py
```

### Features

* OAuth Login
* Send Email
* Attach Resume
* Log Results

### Deliverable

Successfully send emails via Gmail.

---

# Phase 9 - Outlook Integration

## Objective

Send approved emails using Outlook.

### Create

```text
backend/services/outlook_sender.py
```

### Features

* Microsoft OAuth
* Send Email
* Attach Resume
* Log Results

### Deliverable

Successfully send emails via Outlook.

---

# Phase 10 - Email Sending Engine

## Objective

Handle bulk email sending safely.

### Create

```text
backend/services/email_sender.py
```

### Rules

Only send:

```text
status = approved
```

Update statuses:

```text
approved -> sent
approved -> failed
```

### Sending Strategy

Batch size:

```text
25 emails
```

Delay:

```text
2-5 seconds
```

between emails.

### Deliverable

Reliable bulk sending.

---

# Phase 11 - Logging & Tracking

## Objective

Maintain complete email history.

### Track

```text
Generated
Approved
Skipped
Sent
Failed
```

### Dashboard Metrics

```text
Total Recruiters
Total Generated
Total Approved
Total Sent
Total Failed
```

### Deliverable

Tracking dashboard works.

---

# Phase 12 - Error Handling

## Objective

Improve reliability.

### Handle

* Invalid files
* Missing fields
* API failures
* Authentication failures
* Empty resume uploads
* Empty recruiter lists

### Deliverable

Application remains stable during failures.

---

# Phase 13 - Testing

## Objective

Validate all modules.

### Test Cases

Recruiter Upload

* CSV upload
* Excel upload
* PDF upload
* Duplicate removal

Resume Parsing

* Valid resume
* Invalid resume

Email Generation

* Single recruiter
* Multiple recruiters

Sending

* Gmail
* Outlook

Approval Workflow

* Approve
* Edit
* Skip

### Deliverable

All critical paths tested.

---

# Phase 14 - Future SaaS Features (Not MVP)

Do NOT implement during MVP.

Future roadmap:

* User authentication
* Multi-user accounts
* Team collaboration
* Recruiter scoring
* Follow-up automation
* Email open tracking
* Reply tracking
* LinkedIn integration
* Job description analysis
* Resume-job matching
* AI recruiter ranking
* Subscription plans
* Payment integration

---

# MVP Completion Criteria

The MVP is considered complete when:

1. Recruiter data can be uploaded.
2. Resume can be uploaded and parsed.
3. Emails can be generated using AI.
4. User can review every email.
5. User can approve emails.
6. Gmail sending works.
7. Outlook sending works.
8. Logs are stored.
9. Dashboard displays sending statistics.
10. No email is sent without approval.

```
```
