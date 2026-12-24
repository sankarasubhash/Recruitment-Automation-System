"""Candidate profile model."""

from typing import TYPE_CHECKING

from sqlalchemy import Float, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.mixins import JSONType, TimestampMixin

if TYPE_CHECKING:
    from app.models.application import Application
    from app.models.resume import Resume


class Candidate(TimestampMixin, Base):
    """A person who can apply to one or more jobs and upload resumes."""

    __tablename__ = "candidates"

    id: Mapped[int] = mapped_column(primary_key=True)
    full_name: Mapped[str] = mapped_column(String(255), nullable=False)
    # Stored lower-cased; unique so one person has one profile.
    email: Mapped[str] = mapped_column(String(320), unique=True, index=True, nullable=False)
    phone: Mapped[str | None] = mapped_column(String(32))
    location: Mapped[str | None] = mapped_column(String(255))
    current_title: Mapped[str | None] = mapped_column(String(255))
    total_experience_years: Mapped[float | None] = mapped_column(Float)
    skills: Mapped[list[str]] = mapped_column(JSONType, default=list, nullable=False)
    education: Mapped[list[str]] = mapped_column(JSONType, default=list, nullable=False)

    resumes: Mapped[list["Resume"]] = relationship(
        back_populates="candidate",
        cascade="all, delete-orphan",
        order_by="Resume.id.desc()",
    )
    applications: Mapped[list["Application"]] = relationship(
        back_populates="candidate", cascade="all, delete-orphan"
    )
