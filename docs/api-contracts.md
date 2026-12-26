# Planned API contracts

All routes will be mounted below `/api/v1`. Names below are planning placeholders, not implemented contracts. Request/response fields and authorization rules must be agreed in the feature pull request that introduces each endpoint.

| Module | Planned endpoint names |
| --- | --- |
| Auth | `POST /auth/login`, `POST /auth/refresh`, `POST /auth/logout`, `GET /auth/me` |
| Jobs | `GET /jobs`, `POST /jobs`, `GET /jobs/{job_id}`, `PATCH /jobs/{job_id}`, `DELETE /jobs/{job_id}` |
| Candidates | `GET /candidates`, `POST /candidates`, `GET /candidates/{candidate_id}`, `PUT /candidates/{candidate_id}` |
| Applications | `GET /applications`, `POST /applications`, `GET /applications/{application_id}`, `PATCH /applications/{application_id}/status` |
| Resumes | `POST /resumes/upload`, `GET /resumes/{resume_id}`, `GET /resumes/{resume_id}/download` |
| Matching | `POST /matching/jobs/{job_id}/candidates`, `GET /matching/applications/{application_id}` |
| Scheduling | `POST /scheduling/availability`, `POST /scheduling/interviews/{interview_id}/confirm` |
| Interviews | `GET /interviews`, `POST /interviews`, `GET /interviews/{interview_id}`, `POST /interviews/{interview_id}/feedback` |
| Approvals | `GET /approvals`, `POST /approvals/{approval_id}/decision` |
| Notifications | `GET /notifications`, `PATCH /notifications/{notification_id}/read` |
| Dashboard | `GET /dashboard/summary`, `GET /dashboard/pipeline` |

The initial API only has `GET /health`. Empty module routers are registered centrally so domain teams can add endpoints without changing the application entry point.

## Implemented: Candidates, Resumes, Applications (Member 2)

Success: `{ "success": true, "message": "...", "data": {...} }`.
Error (all errors, including validation): `{ "success": false, "message": "Candidate not found.", "data": null }`.
IDs are named `candidate_id`, `resume_id`, `application_id`. Status values are UPPERCASE (`APPLIED`, `SCREENING`, `SHORTLISTED`, `INTERVIEW`, `OFFERED`, `HIRED`, `REJECTED`, `WITHDRAWN`); lowercase is accepted on input. Resume `parse_status` is `PENDING` / `PARSED` / `FAILED`.
Auth is not enforced yet (TODO once the auth module lands).

### Candidates
| Endpoint | Notes |
| --- | --- |
| `POST /candidates` | Body: `full_name`, `email`, optional `phone`, `location`, `current_title`, `total_experience_years`, `skills[]`. `201`; `409` if email exists (emails are stored lowercase); `422` on invalid input. |
| `GET /candidates?skip=0&limit=20&q=` | `q` searches name/email. `limit` max 100. |
| `GET /candidates/{id}` | Profile plus `resumes[]` (newest first). `404` if missing. |
| `PUT /candidates/{id}` | Update candidate. Only the fields you send are changed. `409` on email clash. |

### Resumes
| Endpoint | Notes |
| --- | --- |
| `POST /resumes/upload` | `multipart/form-data`: `candidate_id` (int) + `file` (.pdf/.docx, max `MAX_UPLOAD_SIZE_MB`, default 10). `201` always when the file is stored; check `data.parse_status` (`PARSED` / `FAILED`, with `parse_error`). Errors: `404` candidate, `415` wrong type, `413` too large, `400` empty/corrupt. Parsed phone, experience, skills and education fill empty profile fields only. |
| `GET /resumes/{id}` | Includes `raw_text` and `parsed_data`. |
| `GET /resumes/{id}/download` | Returns the original file (`Content-Disposition: attachment`). `404` if the record or the stored file is missing. |

`parsed_data` keys: `full_name`, `email`, `phone`, `links`, `skills`, `total_experience_years`, `education`, `email_matches_profile`.
Files are saved at `storage/resumes/temporary/<candidate_id>/<uuid>.<ext>`; `storage_path` is relative to that root.

### Applications
| Endpoint | Notes |
| --- | --- |
| `POST /applications` | Body: `candidate_id`, `job_id`, optional `resume_id` (defaults to the candidate's latest resume), `cover_letter`. `201`; `404` candidate; `409` already applied; `400` resume belongs to someone else. Job existence is not checked until the Jobs model merges. |
| `GET /applications?candidate_id=&job_id=&status=&skip=&limit=` | Filters optional. |
| `GET /applications/{id}` | |
| `PATCH /applications/{id}/status` | Body `{ "status": "SHORTLISTED" }` (any value from the list above). |
