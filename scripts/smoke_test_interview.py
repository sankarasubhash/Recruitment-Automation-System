import argparse
import json
import random
import sys
from datetime import datetime, timedelta, timezone
from typing import Any

import httpx

BASE_URL = "http://localhost:8001"
REQUEST_TIMEOUT_SECONDS = 150.0
RECRUITER_ID = 1
CANDIDATE_ID = 1
JOB_ID = 1


class SmokeTestError(RuntimeError):
    pass


def _format_detail(detail: Any) -> str:
    if isinstance(detail, str):
        return detail
    return json.dumps(detail, ensure_ascii=False)


def _request(
    client: httpx.Client,
    step: str,
    method: str,
    path: str,
    **kwargs: Any,
) -> Any:
    try:
        response = client.request(method, path, **kwargs)
    except httpx.HTTPError as error:
        print(
            f"ERROR step={step} status=unavailable detail={error}",
            file=sys.stderr,
        )
        raise SmokeTestError from None

    try:
        payload = response.json()
    except ValueError:
        payload = response.text

    if not response.is_success:
        detail = payload.get("detail", payload) if isinstance(payload, dict) else payload
        print(
            f"ERROR step={step} status={response.status_code} "
            f"detail={_format_detail(detail)}",
            file=sys.stderr,
        )
        raise SmokeTestError

    return payload


def _good_answer(
    question: str,
    job_description: str,
    skills: list[str],
    index: int,
) -> str:
    role = f"{job_description} {' '.join(skills)}".casefold()
    topic = question.casefold()
    if "analyst" in role or "data" in role:
        if any(word in topic for word in ("python", "script", "automat")):
            return (
                "I automated a weekly sales analysis with a Python script using "
                "pandas to validate input files, calculate the agreed metrics, and "
                "export a report. I added checks for missing columns and duplicate "
                "rows, compared the output with a manually verified sample, and "
                "reduced a recurring task from several hours to minutes."
            )
        if any(word in topic for word in ("collaborat", "stakeholder", "non-technical")):
            return (
                "A sales team asked for a report but used different definitions of "
                "an active customer. I held a short requirements session, mapped "
                "their terms to source fields, and shared a draft SQL report for "
                "review. We agreed on one definition and the team adopted the "
                "validated report for its weekly decisions."
            )
        if any(word in topic for word in ("tableau", "dashboard", "validat", "accurate")):
            return (
                "For a Tableau dashboard, I reconciled headline totals with a "
                "separate SQL query, checked representative records against the "
                "source, and tested filters and date boundaries. I also reviewed "
                "metric definitions with the owner; the checks caught a filter "
                "issue before the dashboard was shared."
            )
        if any(word in topic for word in ("sql", "query", "report")):
            return (
                "In a weekly sales report, stakeholders saw inconsistent totals. "
                "I traced the issue to a one-to-many join, checked counts against "
                "the source, and rewrote the SQL using a deduplicated customer "
                "dimension. I added reconciliation checks and reviewed definitions "
                "with users; the refresh became faster and totals stayed consistent."
            )
        if any(word in topic for word in ("quality", "clean", "missing", "inconsistent")):
            return (
                "I found duplicate customer IDs and inconsistent dates in a "
                "monthly dataset. I profiled nulls and duplicates in Python, "
                "standardized the dates, and reconciled row counts with the source. "
                "I documented assumptions and added repeatable validation checks "
                "that caught the same issue before the next report."
            )
        if any(word in topic for word in ("trend", "insight", "analy", "problem")):
            return (
                "After a conversion drop, I grouped funnel events by channel and "
                "week in SQL, checked for tracking changes, and found one campaign "
                "segment drove most of the decline. I shared a targeted "
                "recommendation, noted the limits of the data, and measured the "
                "result in a follow-up."
            )
        if any(word in topic for word in ("communicat", "present", "stakeholder")):
            return (
                "I presented a dashboard by leading with the decision stakeholders "
                "needed to make, then showed three key measures and explained their "
                "definitions. I included a drill-down, stated the data limitations, "
                "and used their feedback to make the next version clearer."
            )
        if any(word in topic for word in ("team", "collaborat", "conflict")):
            return (
                "For a reporting change, I aligned with product and engineering on "
                "the metric definition and source, shared an early test result, and "
                "tracked open issues. I validated the final numbers against the "
                "source system, which avoided late rework and helped the team adopt "
                "the report."
            )
        if any(word in topic for word in ("deadline", "priorit", "manage")):
            return (
                "When two analyses had the same deadline, I compared their business "
                "impact with the requester, delivered the decision-critical metric "
                "first, and explained the trade-offs and timing. I then completed "
                "the supporting detail and checked both results with their users."
            )
        return (
            "I would start with the business question, use SQL or Python to inspect "
            "the relevant data, and verify the result against the source. In one "
            "reporting project, those checks exposed a duplicate join; I corrected "
            "it, documented the definition, and confirmed the revised totals with "
            "the stakeholders."
        )
    if "human resources" in role or "hr " in role or "hr," in role:
        if any(word in topic for word in ("priorit", "competing", "multiple requests")):
            return (
                "I rank open roles by business impact, deadline, and how long each "
                "position has been vacant, then confirm the order with the hiring "
                "managers. I use the same job-related selection standards for every "
                "role, communicate realistic timelines, and track progress so an "
                "urgent request does not make the process unfair."
            )
        if any(word in topic for word in ("hris", "record", "secure", "access control")):
            return (
                "I maintained accurate HRIS records by using required fields and "
                "standard definitions, checking changes against approved documents, "
                "and running regular reports for missing or inconsistent values. "
                "Access was role-based, and I followed the correction and audit "
                "process so employee information remained accurate and restricted."
            )
        if any(word in topic for word in ("compliance gap", "compliance issue", "policy gap")):
            return (
                "During a policy review, I noticed a required approval was missing "
                "from the documented process. I checked the current guidance with "
                "the HR lead, mapped the affected steps, and updated the checklist "
                "and manager instructions after approval. I then reviewed a sample "
                "of cases to confirm the new control was being followed."
            )
        if any(
            word in topic
            for word in (
                "recruit",
                "hiring",
                "candidate",
                "interview",
                "position",
                "source",
                "sourcing",
                "hard-to-fill",
            )
        ):
            return (
                "For an operations vacancy, I sourced applicants through the "
                "company careers page and referrals, agreed on job-related criteria "
                "with the manager, and used a consistent scorecard in structured "
                "interviews. I tracked time-to-fill and candidate progress, gave "
                "timely updates, and helped the manager document an evidence-based "
                "selection."
            )
        if any(word in topic for word in ("employee", "conflict", "grievance", "complaint")):
            return (
                "When an employee raised a scheduling concern, I listened privately, "
                "clarified the facts, and documented the issue objectively. I checked "
                "the relevant policy and involved the appropriate HR lead before "
                "explaining the next steps, while sharing details only with people "
                "who needed them."
            )
        if any(word in topic for word in ("onboard", "new hire", "orientation")):
            return (
                "For a new hire, I coordinated the manager, IT access, required "
                "documents, and first-week meetings with a checklist. I confirmed "
                "each item was complete, asked the employee what was still unclear, "
                "and adjusted the instructions to make the next onboarding smoother."
            )
        if any(word in topic for word in ("policy", "compliance", "confidential")):
            return (
                "When handling a policy-sensitive employee record, I checked the "
                "current guidance, verified the information with the authorized "
                "source, and limited access to the people involved. I documented the "
                "decision and explained the process without disclosing unrelated "
                "personal details."
            )
        if any(word in topic for word in ("fair", "bias", "divers", "equity")):
            return (
                "I helped keep a selection process fair by agreeing on consistent, "
                "job-related criteria before reviewing applicants. I used the same "
                "scorecard for each person, recorded evidence rather than assumptions, "
                "and checked that the process gave candidates a clear opportunity "
                "to demonstrate the required skills."
            )
        if any(word in topic for word in ("team", "collaborat", "manager", "stakeholder")):
            return (
                "I aligned with the hiring manager on the role requirements and "
                "decision timeline, then shared concise progress updates and flagged "
                "a delay early. We agreed on the next actions, kept candidates "
                "informed, and completed the process without losing track of "
                "documentation."
            )
        if any(word in topic for word in ("priorit", "deadline", "urgent", "manage")):
            return (
                "When several HR requests arrived together, I prioritized statutory "
                "deadlines and employee impact, confirmed expectations with requesters, "
                "and tracked each follow-up. I kept sensitive details restricted and "
                "communicated any revised timing before it became a surprise."
            )
        return (
            "I would clarify the employee or business need, check the relevant HR "
            "process, and document actions consistently. In a hiring case, I used "
            "job-related criteria and a structured scorecard, kept the candidate "
            "informed, and confirmed the final decision with the manager."
        )
    generic_answers = [
        "I would clarify the goal and constraints, review the available evidence, and agree on a measurable outcome before choosing an approach.",
        "I would break the problem into smaller steps, prioritize the highest-impact risk, and check progress against the expected result.",
        "I would communicate early with the people affected, ask clarifying questions, and document decisions so responsibilities stay clear.",
        "I would verify the inputs, check for errors or bias, and explain any limitations before sharing a recommendation.",
        "I would define success up front, compare the result with a baseline, and use feedback to improve the process.",
    ]
    return generic_answers[index]


def run_smoke_test(
    job_description: str,
    skills: list[str],
    base_url: str,
) -> int:
    step = "create slot"
    try:
        start_time = (
            datetime.now(timezone.utc)
            + timedelta(days=random.randint(2, 30))
        ).replace(
            hour=random.randint(9, 16),
            minute=random.choice((0, 30)),
            second=0,
            microsecond=0,
        )
        end_time = start_time + timedelta(minutes=30)

        with httpx.Client(
            base_url=base_url.rstrip("/"),
            timeout=REQUEST_TIMEOUT_SECONDS,
        ) as client:
            slot_result = _request(
                client,
                step,
                "POST",
                "/api/v1/interview-slots",
                json=[
                    {
                        "recruiter_id": RECRUITER_ID,
                        "candidate_id": None,
                        "job_id": JOB_ID,
                        "start_time": start_time.isoformat(),
                        "end_time": end_time.isoformat(),
                    }
                ],
            )
            if not isinstance(slot_result, list) or not slot_result:
                raise ValueError("Slot creation returned no slot")
            slot = slot_result[0]
            slot_id = slot["id"]

            step = "book slot"
            _request(
                client,
                step,
                "POST",
                f"/api/v1/interview-slots/{slot_id}/book",
                json={"candidate_id": CANDIDATE_ID},
            )

            step = "accept slot"
            _request(
                client,
                step,
                "PATCH",
                f"/api/v1/interview-slots/{slot_id}/response",
                json={"action": "accept", "note": "Accepted by manual smoke test"},
            )

            step = "generate questions"
            interview = _request(
                client,
                step,
                "POST",
                "/api/v1/interviews/generate-questions",
                json={
                    "slot_id": slot_id,
                    "job_description": job_description,
                    "candidate_skills": skills,
                },
            )
            interview_id = interview["interview_id"]
            questions = interview["questions"]
            if len(questions) != 10:
                raise ValueError(
                    f"Question generation returned {len(questions)} questions"
                )

            step = "start interview"
            _request(
                client,
                step,
                "POST",
                f"/api/v1/interviews/{interview_id}/start",
            )

            step = "submit answers"
            answers = [
                {
                    "question_id": question["id"],
                    "answer_text": (
                        _good_answer(
                            question["question_text"],
                            job_description,
                            skills,
                            index,
                        )
                        if index < 5
                        else "I don't know."
                    ),
                }
                for index, question in enumerate(questions)
            ]
            _request(
                client,
                step,
                "POST",
                f"/api/v1/interviews/{interview_id}/answers",
                json={"answers": answers},
            )

            step = "score interview"
            scoring = _request(
                client,
                step,
                "POST",
                f"/api/v1/interviews/{interview_id}/score",
            )
            scores = {
                answer["question_id"]: answer
                for answer in scoring["answers"]
            }

            print(f"Interview {interview_id} | {job_description.splitlines()[0]}")
            print()
            for index, question in enumerate(questions):
                answer = answers[index]["answer_text"]
                result = scores[question["id"]]
                print(f"{index + 1}. Question: {question['question_text']}")
                print(f"   Answer: {answer}")
                print(f"   Score: {result['score']:.1f}/10")
                print(f"   Feedback: {result['feedback']}")
                print()

            good_scores = [
                scores[questions[index]["id"]]["score"] for index in range(5)
            ]
            poor_scores = [
                scores[questions[index]["id"]]["score"] for index in range(5, 10)
            ]
            print(f"Total score: {scoring['total_score']:.1f}/100")
            print(f"Good-answer average: {sum(good_scores) / len(good_scores):.1f}/10")
            print(f"Poor-answer average: {sum(poor_scores) / len(poor_scores):.1f}/10")
        return 0
    except SmokeTestError:
        return 1
    except Exception as error:
        print(
            f"ERROR step={step} status=unavailable detail={error}",
            file=sys.stderr,
        )
        return 1


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="backslashreplace")
    parser = argparse.ArgumentParser(
        description="Run a manual end-to-end interview API smoke test."
    )
    parser.add_argument(
        "--job-description",
        default=(
            "Data Analyst responsible for reliable reporting, SQL analysis, "
            "data quality, and communicating insights to business teams."
        ),
    )
    parser.add_argument(
        "--skills",
        nargs="+",
        default=["SQL", "Excel", "Python", "data visualization"],
        help="Candidate skills, passed as one or more values.",
    )
    parser.add_argument("--base-url", default=BASE_URL)
    args = parser.parse_args()
    return run_smoke_test(args.job_description, args.skills, args.base_url)


if __name__ == "__main__":
    raise SystemExit(main())
