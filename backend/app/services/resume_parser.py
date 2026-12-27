"""Resume text extraction and rule-based candidate-information extraction.

Provides deterministic PDF/DOCX text and profile extraction, with optional Groq
enrichment for additional skills, education, and experience details.
"""

import io
import json
import logging
import re
from datetime import date

from pydantic import BaseModel, Field

from app.core.config import settings

logger = logging.getLogger(__name__)


class ResumeParseError(Exception):
    """The file could not be read or contains no extractable text."""


class ParsedResume(BaseModel):
    full_name: str | None = None
    email: str | None = None
    phone: str | None = None
    links: list[str] = Field(default_factory=list)
    skills: list[str] = Field(default_factory=list)
    total_experience_years: float | None = None
    education: list[str] = Field(default_factory=list)


# --------------------------------------------------------------------------- #
# Text extraction
# --------------------------------------------------------------------------- #
def extract_text(data: bytes, extension: str) -> str:
    """Return plain text from a PDF or DOCX file's bytes."""
    ext = extension.lower().lstrip(".")
    if ext == "pdf":
        return _extract_pdf(data)
    if ext == "docx":
        return _extract_docx(data)
    raise ResumeParseError(f"Unsupported file type: .{ext}")


def _extract_pdf(data: bytes) -> str:
    from pypdf import PdfReader

    try:
        reader = PdfReader(io.BytesIO(data))
        if reader.is_encrypted and not reader.decrypt(""):
            raise ResumeParseError("PDF is password-protected.")
        pages = [(page.extract_text() or "") for page in reader.pages]
    except ResumeParseError:
        raise
    except Exception as exc:  # pypdf raises many error types for damaged files
        raise ResumeParseError("PDF could not be read.") from exc
    return _clean("\n".join(pages))


def _extract_docx(data: bytes) -> str:
    from docx import Document
    from docx.table import Table
    from docx.text.paragraph import Paragraph

    try:
        doc = Document(io.BytesIO(data))
        lines: list[str] = []
        for child in doc.element.body.iterchildren():  # keep document order
            if child.tag.endswith("}p"):
                lines.append(Paragraph(child, doc).text)
            elif child.tag.endswith("}tbl"):
                for row in Table(child, doc).rows:
                    seen: set[int] = set()
                    cells: list[str] = []
                    for cell in row.cells:
                        if id(cell._tc) in seen:  # merged cells repeat
                            continue
                        seen.add(id(cell._tc))
                        if cell.text.strip():
                            cells.append(cell.text.strip())
                    lines.extend(cells)
    except Exception as exc:
        raise ResumeParseError("DOCX could not be read.") from exc
    return _clean("\n".join(lines))


def _clean(text: str) -> str:
    text = text.replace("\r\n", "\n").replace("\r", "\n").replace("\x00", "")
    text = re.sub(r"[ \t\u00a0]+", " ", text)
    text = re.sub(r" *\n *", "\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


# --------------------------------------------------------------------------- #
# Information extraction
# --------------------------------------------------------------------------- #
def parse_resume(text: str, today: date | None = None) -> ParsedResume:
    """Extract structured candidate information from resume text."""
    today = today or date.today()
    lines = [ln.strip() for ln in text.split("\n")]
    lines = [ln for ln in lines if ln]
    sections = _split_sections(lines)

    return ParsedResume(
        full_name=_find_name(lines),
        email=_find_email(text),
        phone=_find_phone(lines),
        links=_find_links(text),
        skills=_find_skills(text, sections.get("skills", [])),
        total_experience_years=_find_experience_years(text, lines, sections, today),
        education=_find_education(lines, sections.get("education", [])),
    )


def enrich_resume_with_ai(text: str, parsed: ParsedResume) -> tuple[ParsedResume, bool]:
    """Use Groq to enrich rule-based resume parsing when an API key is configured.

    The rules remain the source of truth when AI is unavailable or returns invalid data.
    Resume text can contain personal data and is sent to the configured Groq API.
    """
    if not settings.groq_api_key:
        return parsed, False

    try:
        from groq import Groq

        response = Groq(api_key=settings.groq_api_key).chat.completions.create(
            model=settings.groq_model,
            messages=[
                {
                    "role": "system",
                    "content": (
                        "Extract only facts explicitly present in the resume. Return a JSON object with "
                        "full_name, email, phone, skills (array of strings), "
                        "total_experience_years (number or null), and education (array of strings). "
                        "Use null or empty arrays when unknown. Do not infer age, gender, or other "
                        "protected characteristics."
                    ),
                },
                {"role": "user", "content": text[:16000]},
            ],
            response_format={"type": "json_object"},
            temperature=0,
        )
        data = json.loads(response.choices[0].message.content or "{}")
        ai = ParsedResume.model_validate(data)
        enriched = ParsedResume(
            full_name=parsed.full_name or ai.full_name,
            email=parsed.email or ai.email,
            phone=parsed.phone or ai.phone,
            links=parsed.links,
            skills=list(dict.fromkeys([*parsed.skills, *ai.skills]))[:50],
            total_experience_years=(
                parsed.total_experience_years
                if parsed.total_experience_years is not None
                else ai.total_experience_years
            ),
            education=list(dict.fromkeys([*parsed.education, *ai.education]))[:5],
        )
        return enriched, True
    except Exception:
        # An AI outage must not prevent a valid resume upload or deterministic parse.
        logger.exception("AI resume enrichment failed; keeping deterministic extraction")
        return parsed, False


# ---- sections -------------------------------------------------------------- #
_HEADING_MAP: dict[str, set[str]] = {
    "skills": {
        "skills", "technical skills", "key skills", "core skills", "core competencies",
        "technical expertise", "skills & tools", "skills and tools", "technologies",
        "tech stack", "technical proficiency", "areas of expertise", "skill set",
    },
    "education": {
        "education", "educational qualifications", "educational qualification",
        "education qualification", "academic qualifications", "academic details",
        "academics", "educational background", "qualifications", "education details",
    },
    "experience": {
        "experience", "work experience", "professional experience", "employment history",
        "work history", "career history", "employment", "internship", "internships",
        "professional background",
    },
    "projects": {"projects", "academic projects", "personal projects", "key projects"},
    "summary": {
        "summary", "professional summary", "profile", "career objective", "objective",
        "about me", "profile summary", "career summary",
    },
    "other": {
        "certifications", "certificates", "courses", "training", "achievements", "awards",
        "hobbies", "interests", "languages", "references", "declaration", "personal details",
        "personal information", "contact", "contact details", "strengths", "publications",
    },
}
_HEADING_LOOKUP = {phrase: key for key, phrases in _HEADING_MAP.items() for phrase in phrases}


def _heading_key(line: str) -> str | None:
    if len(line) > 45:
        return None
    cleaned = re.sub(r"^[\s\-•*#\d.)]+", "", line).strip().rstrip(":").strip().lower()
    return _HEADING_LOOKUP.get(re.sub(r"\s+", " ", cleaned))


def _split_sections(lines: list[str]) -> dict[str, list[str]]:
    sections: dict[str, list[str]] = {}
    current = "header"
    for line in lines:
        key = _heading_key(line)
        if key:
            current = key
            sections.setdefault(current, [])
            continue
        sections.setdefault(current, []).append(line)
    return sections


# ---- contact --------------------------------------------------------------- #
_EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}")
_PHONE_RE = re.compile(r"(?<![\w/])(\+?\d[\d\s().-]{8,18}\d)(?![\w/])")
_ID_WORDS = re.compile(r"aadhaar|aadhar|passport|pan\s*(?:no|number|card)|\bid\b", re.I)


def _find_email(text: str) -> str | None:
    match = _EMAIL_RE.search(text)
    return match.group(0).lower() if match else None


def _find_phone(lines: list[str]) -> str | None:
    for line in lines:
        if _ID_WORDS.search(line):
            continue
        for match in _PHONE_RE.finditer(line):
            raw = match.group(1)
            if 10 <= len(re.sub(r"\D", "", raw)) <= 13:
                return re.sub(r"\s+", " ", raw).strip()
    return None


_LINK_RE = re.compile(
    r"(?:https?://)?(?:www\.)?(?:linkedin\.com/in/|github\.com/)[A-Za-z0-9_\-./%]+", re.I
)


def _find_links(text: str) -> list[str]:
    found: list[str] = []
    for match in _LINK_RE.finditer(text):
        link = match.group(0).rstrip("./-")
        if not link.lower().startswith("http"):
            link = "https://" + link
        if link not in found:
            found.append(link)
    return found[:5]


_NAME_STOPWORDS = {
    "resume", "curriculum", "vitae", "cv", "profile", "summary", "objective", "contact",
    "address", "email", "phone", "mobile", "experience", "education", "skills", "career",
    "details", "personal", "portfolio", "engineer", "developer", "manager", "analyst",
    "designer", "consultant", "intern", "architect", "administrator", "specialist",
}
_NAME_WORD_RE = re.compile(r"^[^\W\d_]+(?:[.'’-][^\W\d_]+)*\.?$")


def _find_name(lines: list[str]) -> str | None:
    for line in lines[:8]:
        candidate = line.strip(" \t|•-–—:")
        if not candidate or "@" in candidate or "http" in candidate.lower():
            continue
        if re.search(r"\d", candidate):
            continue
        words = candidate.split()
        if not 2 <= len(words) <= 4:
            continue
        if any(w.lower().strip(".,") in _NAME_STOPWORDS for w in words):
            continue
        if not all(_NAME_WORD_RE.match(w) for w in words):
            continue
        return candidate.title() if candidate.isupper() else candidate
    return None


# ---- skills ---------------------------------------------------------------- #
_SKILL_VOCAB = [
    # languages
    "Python", "Java", "JavaScript", "TypeScript", "C++", "C#", "Golang", "Rust", "Kotlin",
    "Swift", "PHP", "Ruby", "Scala", "Perl", "MATLAB", "Bash", "SQL", "PL/SQL", "T-SQL",
    "HTML", "CSS",
    # frameworks / web
    "FastAPI", "Django", "Flask", "Spring Boot", "Spring", "Node.js", "Express.js", "React",
    "React.js", "Angular", "Vue.js", "Next.js", "jQuery", "Bootstrap", "Tailwind CSS", ".NET",
    "ASP.NET", "Laravel", "Redux", "REST API", "GraphQL", "Microservices",
    # data
    "PostgreSQL", "MySQL", "MongoDB", "Redis", "SQLite", "Oracle", "SQL Server", "Elasticsearch",
    "Cassandra", "DynamoDB", "Snowflake", "BigQuery", "Pandas", "NumPy", "SciPy", "Scikit-learn",
    "Spark", "PySpark", "Hadoop", "Hive", "Kafka", "Airflow", "Power BI", "Tableau", "Excel",
    "SQLAlchemy", "Alembic",
    # AI / ML
    "Machine Learning", "Deep Learning", "NLP", "Computer Vision", "TensorFlow", "PyTorch",
    "Keras", "LangChain", "LangGraph", "LangSmith", "LLM", "Generative AI", "OpenAI",
    "Hugging Face", "RAG", "Prompt Engineering",
    # devops / tools
    "Docker", "Kubernetes", "AWS", "Azure", "GCP", "Terraform", "Ansible", "Jenkins",
    "GitHub Actions", "GitLab CI", "CI/CD", "Git", "GitHub", "Linux", "Nginx", "Celery",
    "RabbitMQ", "Prometheus", "Grafana", "Jira", "Postman", "Figma",
    # testing / process
    "Selenium", "Pytest", "JUnit", "Agile", "Scrum",
    # business
    "SAP", "Salesforce", "Project Management", "Data Analysis", "Customer Support",
    "Digital Marketing", "Accounting",
]
_SKILL_RE = re.compile(
    r"(?<![\w+#.])(" + "|".join(re.escape(s) for s in sorted(_SKILL_VOCAB, key=len, reverse=True)) + r")(?![\w+#])",
    re.I,
)
_CANONICAL = {s.lower(): s for s in _SKILL_VOCAB}
_SKILL_SPLIT_RE = re.compile(r"[,;|•●▪·]|\s{2,}|\s/\s")
_SKILL_NOISE = {"and", "etc", "etc.", "others", "other", "various", "more"}


def _find_skills(text: str, skill_section: list[str]) -> list[str]:
    skills: list[str] = []
    seen: set[str] = set()

    def add(skill: str) -> None:
        key = skill.lower()
        if key not in seen and len(skills) < 50:
            seen.add(key)
            skills.append(_CANONICAL.get(key, skill))

    for line in skill_section:
        if ":" in line:
            label, _, rest = line.partition(":")
            if len(label.split()) <= 4:
                line = rest
        for token in _SKILL_SPLIT_RE.split(line):
            token = token.strip(" .-–—*()")
            if (
                token
                and token.lower() not in _SKILL_NOISE
                and len(token) <= 40
                and len(token.split()) <= 4
                and re.search(r"[A-Za-z]", token)
            ):
                add(token)
    # Strip profile URLs first so "github.com/..." is not mistaken for a GitHub skill.
    for match in _SKILL_RE.finditer(_LINK_RE.sub(" ", text)):
        add(match.group(1))
    return skills


# ---- experience ------------------------------------------------------------ #
_EXPLICIT_RES = [
    re.compile(
        r"(\d{1,2}(?:\.\d)?)\s*\+?\s*(?:years?|yrs?)(?:\s+of)?\s+(?:[\w-]+\s+){0,3}?experience", re.I
    ),
    re.compile(r"experience\s*(?:of|:|-)?\s*(\d{1,2}(?:\.\d)?)\s*\+?\s*(?:years?|yrs?)", re.I),
]
_MONTH_NAMES = "jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec"
_MONTHS = {m: i for i, m in enumerate(["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], 1)}
_DATE_PART = rf"(?:(?:{_MONTH_NAMES})[a-z]*\.?,?\s+(?:19|20)\d{{2}}|\d{{1,2}}/(?:19|20)\d{{2}}|(?:19|20)\d{{2}})"
_RANGE_RE = re.compile(
    rf"(?P<s>{_DATE_PART})\s*(?:-|–|—|to)\s*(?P<e>{_DATE_PART}|present|current|till\s+date|now|ongoing)",
    re.I,
)


def _to_month_index(token: str, today: date, *, is_end: bool) -> int | None:
    token = token.strip().lower()
    if token in {"present", "current", "now", "ongoing"} or token.startswith("till"):
        return today.year * 12 + today.month
    year_match = re.search(r"(19|20)\d{2}", token)
    if not year_match:
        return None
    year = int(year_match.group(0))
    month_match = re.match(rf"({_MONTH_NAMES})", token)
    slash_match = re.match(r"(\d{1,2})/", token)
    if month_match:
        month = _MONTHS[month_match.group(1)[:3]]
    elif slash_match and 1 <= int(slash_match.group(1)) <= 12:
        month = int(slash_match.group(1))
    else:  # year only: assume start of year for starts, end of year for ends
        month = 12 if is_end else 1
    return year * 12 + month


def _find_experience_years(
    text: str, lines: list[str], sections: dict[str, list[str]], today: date
) -> float | None:
    explicit: list[float] = []
    for pattern in _EXPLICIT_RES:
        for match in pattern.finditer(text):
            value = float(match.group(1))
            if 0 < value <= 50:
                explicit.append(value)
    if explicit:
        return round(max(explicit), 1)

    # Fall back to the union of dated ranges, ignoring education/projects/summary blocks.
    if "experience" in sections:
        scan = sections["experience"]
    else:
        skip = {"education", "projects", "summary", "other", "skills"}
        scan = [ln for key, block in sections.items() if key not in skip for ln in block]
    intervals: list[tuple[int, int]] = []
    for line in scan:
        for match in _RANGE_RE.finditer(line):
            start = _to_month_index(match.group("s"), today, is_end=False)
            end = _to_month_index(match.group("e"), today, is_end=True)
            if start is not None and end is not None and end >= start:
                intervals.append((start, end))
    if not intervals:
        return None
    intervals.sort()
    merged = [intervals[0]]
    for start, end in intervals[1:]:
        last_start, last_end = merged[-1]
        if start <= last_end:
            merged[-1] = (last_start, max(last_end, end))
        else:
            merged.append((start, end))
    months = sum(end - start for start, end in merged)
    years = round(months / 12, 1)
    return years if 0 < years <= 50 else None


# ---- education ------------------------------------------------------------- #
_DEGREE_WORDS = re.compile(
    r"(?<!\w)(?:bachelor(?:'s|s)?|master(?:'s|s)?|doctorate|diploma|higher secondary|intermediate)(?!\w)", re.I
)
_DEGREE_ABBR = re.compile(
    r"(?<!\w)(?:B\.?\s?Tech|B\.E\.?|BE|B\.?Sc\.?|B\.?Com\.?|BCA|BBA|B\.A\.?|BA|M\.?\s?Tech|M\.E\.?|ME"
    r"|M\.?Sc\.?|M\.?Com\.?|MCA|MBA|M\.A\.?|MA|Ph\.?D\.?|HSC|SSC)(?!\w)"
)
_INSTITUTION_RE = re.compile(r"university|college|institute|school|academy|polytechnic", re.I)
_YEAR_RE = re.compile(r"(?:19|20)\d{2}")


def _find_education(lines: list[str], section: list[str]) -> list[str]:
    in_section = bool(section)
    pool = section if in_section else lines
    results: list[str] = []
    for i, line in enumerate(pool):
        has_degree = bool(_DEGREE_WORDS.search(line) or _DEGREE_ABBR.search(line))
        if not has_degree:
            continue
        # Outside an Education heading, only trust lines that also name an institution.
        if not in_section and not _INSTITUTION_RE.search(line):
            continue
        entry = line.strip(" -•*\t")
        if i + 1 < len(pool):
            nxt = pool[i + 1].strip(" -•*\t")
            nxt_is_degree = bool(_DEGREE_WORDS.search(nxt) or _DEGREE_ABBR.search(nxt))
            if not nxt_is_degree and (_INSTITUTION_RE.search(nxt) or _YEAR_RE.search(nxt)):
                entry = f"{entry} | {nxt}"
        entry = entry[:200]
        if entry not in results:
            results.append(entry)
        if len(results) >= 5:
            break
    return results
