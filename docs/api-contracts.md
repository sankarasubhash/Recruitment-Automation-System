# Planned API contracts

All routes will be mounted below `/api/v1`. Names below are planning placeholders, not implemented contracts. Request/response fields and authorization rules must be agreed in the feature pull request that introduces each endpoint.

| Module | Planned endpoint names |
| --- | --- |
| Auth | `POST /auth/login`, `POST /auth/refresh`, `POST /auth/logout`, `GET /auth/me` |
| Jobs | `GET /jobs`, `POST /jobs`, `GET /jobs/{job_id}`, `PATCH /jobs/{job_id}`, `DELETE /jobs/{job_id}` |
| Candidates | `GET /candidates`, `POST /candidates`, `GET /candidates/{candidate_id}`, `PATCH /candidates/{candidate_id}` |
| Applications | `GET /applications`, `POST /applications`, `GET /applications/{application_id}`, `PATCH /applications/{application_id}/status` |
| Resumes | `POST /resumes/upload`, `GET /resumes/{resume_id}`, `DELETE /resumes/{resume_id}` |
| Matching | `POST /matching/jobs/{job_id}/candidates`, `GET /matching/applications/{application_id}` |
| Scheduling | `POST /scheduling/availability`, `POST /scheduling/interviews/{interview_id}/confirm` |
| Interviews | `GET /interviews`, `POST /interviews`, `GET /interviews/{interview_id}`, `POST /interviews/{interview_id}/feedback` |
| Approvals | `GET /approvals`, `POST /approvals/{approval_id}/decision` |
| Notifications | `GET /notifications`, `PATCH /notifications/{notification_id}/read` |
| Dashboard | `GET /dashboard/summary`, `GET /dashboard/pipeline` |

The initial API only has `GET /health`. Empty module routers are registered centrally so domain teams can add endpoints without changing the application entry point.
