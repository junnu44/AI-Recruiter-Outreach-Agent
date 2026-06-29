"""
Email Prompt Templates - AI prompt templates for email generation.

Prompts are stored separately from service logic (Rule 11).
Never hardcode prompts inside service files.

Each template uses Python string .format() placeholders for variable
injection at generation time.
"""


# =============================================
# Recruiter Outreach Email Prompt
# =============================================

RECRUITER_EMAIL_SYSTEM_PROMPT: str = (
    "You are a professional email writer helping job seekers craft personalized, "
    "human-sounding outreach emails to recruiters. Your emails should be concise, "
    "confident, and professional — never desperate or generic. "
    "You always write in the first person from the perspective of the job seeker."
)

RECRUITER_EMAIL_USER_PROMPT: str = """Write a personalized recruiter outreach email using the information below.

## Recruiter Information
- Recruiter Name: {recruiter_name}
- Company: {company}
- Recruiter Role: {recruiter_role}

## Job Seeker Information
- Target Role: {target_role}
- Key Skills: {skills}
- Notable Projects: {projects}
- Education: {education}
- Experience: {experience}

## Requirements
1. Generate both a subject line and email body.
2. Keep the email body under 150 words.
3. Use professional but human-like language — not robotic.
4. Mention 2-3 relevant skills from the list above.
5. Reference 1 notable project if available.
6. Mention the target role clearly.
7. Mention the company name if provided.
8. End with a clear call to action (e.g., open to a brief call).
9. Do NOT include placeholders like [Your Name] — write a complete email.
10. Do NOT include greetings like "Dear Hiring Manager" — use the recruiter's first name.

## Output Format
Respond in EXACTLY this JSON format with no extra text:
{{"subject": "Your subject line here", "body": "Your email body here"}}
"""


# =============================================
# Regeneration Prompt (with feedback)
# =============================================

RECRUITER_EMAIL_REGENERATE_PROMPT: str = """Rewrite the following recruiter outreach email based on the feedback provided.

## Original Email
Subject: {original_subject}
Body: {original_body}

## Recruiter Information
- Recruiter Name: {recruiter_name}
- Company: {company}

## Job Seeker Information
- Target Role: {target_role}
- Key Skills: {skills}

## Feedback
{feedback}

## Requirements
1. Address the feedback while keeping the email professional.
2. Keep the email body under 150 words.
3. Maintain a human-like, confident tone.

## Output Format
Respond in EXACTLY this JSON format with no extra text:
{{"subject": "Your subject line here", "body": "Your email body here"}}
"""
