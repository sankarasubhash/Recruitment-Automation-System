# Planned database design

This is a conceptual starting point, not a finalized schema. No tables have been created. Confirm constraints, retention, access control, and migration strategy before implementing models.

| Entity | Purpose and relationships |
| --- | --- |
| User | Recruiter, interviewer, or administrator identity; owns or participates in jobs and reviews. |
| Job | Hiring requisition and role requirements; has applications and interview stages. |
| Candidate | Person profile; can have multiple applications and resumes. |
| Resume | File metadata and storage key; belongs to a candidate and may have parser results. |
| Application | Candidate's application to one job; links candidate and job and tracks stage/status. |
| MatchResult | Evaluation metadata for an application/job pairing; links to the inputs and model run metadata. |
| Interview | Scheduled event for an application; has participants and feedback. |
| InterviewFeedback | Reviewer notes and structured evaluation; belongs to an interview and reviewer. |
| Approval | Decision request tied to an application or hiring action; records approver and outcome. |
| Notification | Delivery/read state for a user and relevant application or interview event. |
| AuditEvent | Change history for sensitive hiring actions and administrative events. |

Expected core relationships: a candidate has many applications; a job has many applications; an application links one candidate and one job and can have many interviews, match results, approvals, and notifications. Resume files should remain in object storage; the database stores metadata and opaque storage references, not file bytes.
