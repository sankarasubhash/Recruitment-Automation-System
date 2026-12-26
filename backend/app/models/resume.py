"""Resume file metadata and parser output.

File bytes live in the storage backend; the database keeps only the opaque
``storage_path`` key plus the extracted text and structured parser result.
"""

import enum
from typing import TYPE_CHECKING

from sqlalchemy import ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.mixins import JSONType, TimestampMixin

if TYPE_CHECKING:
    from app.models.candidate import Candidate


class ParseStatus(str, enum.Enum):
    PENDING = "PENDING"
    PARSED = "PARSED"
    FAILED = "FAILED"


class Resume(TimestampMixin, Base):
    __tablename__ = "resumes"

    id: Mapped[int] = mapped_column(primary_key=True)
    candidate_id: Mapped[int] = mapped_column(
        ForeignKey("candidates.id", ondelete="CASCADE"), index=True, nullable=False
    )
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    content_type: Mapped[str] = mapped_column(String(100), nullable=False)
    file_size: Mapped[int] = mapped_column(Integer, nullable=False)
    sha256: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    # Where the file lives, e.g. "temporary/12/<uuid>.pdf" for the local backend.
    storage_backend: Mapped[str] = mapped_column(String(20), default="local", nullable=False)
    storage_path: Mapped[str] = mapped_column(String(500), nullable=False)
    raw_text: Mapped[str | None] = mapped_column(Text)
    parsed_data: Mapped[dict | None] = mapped_column(JSONType)
    parse_status: Mapped[str] = mapped_column(
        String(20), default=ParseStatus.PENDING.value, nullable=False
    )
    parse_error: Mapped[str | None] = mapped_column(String(500))

    candidate: Mapped["Candidate"] = relationship(back_populates="resumes")
