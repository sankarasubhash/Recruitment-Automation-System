# Recruitment workflow

The following is the planned end-to-end workflow. It documents the product path without implementing it.

1. A recruiter signs in and creates a job with role requirements, location, and hiring stages.
2. The recruiter publishes the job and candidates submit applications with contact details and resumes.
3. Resume files are stored in the configured object store; metadata and application state are recorded in PostgreSQL.
4. The resume parser extracts structured experience, skills, education, and other relevant fields for recruiter review.
5. Matching compares candidate profiles with job requirements and presents explainable signals for human review.
6. Recruiters review candidates, record decisions, and move applications through the configured stages.
7. Interviewers coordinate available times; scheduling sends invitations and records interview feedback.
8. Approval steps route hiring decisions to the appropriate reviewers.
9. Notifications communicate application and scheduling updates through configured channels.
10. Recruiters use dashboard views to follow pipeline activity and operational metrics.

AI outputs should support recruiter decisions. The team must define validation, privacy, retention, and human review rules before enabling AI-assisted screening in production.
