"""Learning-state tables only. No question text, taxonomy copies or content FKs."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    ForeignKey,
    Index,
    Integer,
    MetaData,
    String,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from app.domain.study.entities import JsonObject
from app.infrastructure.db.types import UTCDateTime


class Base(DeclarativeBase):
    metadata = MetaData(
        naming_convention={
            "pk": "pk_%(table_name)s",
            "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
            "uq": "uq_%(table_name)s_%(column_0_name)s",
            "ck": "ck_%(table_name)s_%(constraint_name)s",
            "ix": "ix_%(table_name)s_%(column_0_name)s",
        }
    )


class StudyProfileModel(Base):
    __tablename__ = "study_profiles"
    __table_args__ = (
        CheckConstraint("length(trim(display_name)) > 0", name="display_name_nonblank"),
        CheckConstraint("length(trim(timezone)) > 0", name="timezone_nonblank"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True)
    display_name: Mapped[str] = mapped_column(String(128))
    timezone: Mapped[str] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(UTCDateTime())


class ReviewStateModel(Base):
    __tablename__ = "review_states"
    __table_args__ = (
        CheckConstraint("length(trim(question_id)) > 0", name="question_id_nonblank"),
        CheckConstraint("version > 0", name="version_positive"),
        CheckConstraint("serialization_version > 0", name="serialization_version_positive"),
        CheckConstraint("length(trim(scheduler_version)) > 0", name="scheduler_version_nonblank"),
        CheckConstraint("jsonb_typeof(fsrs_card) = 'object'", name="fsrs_card_object"),
        CheckConstraint("jsonb_typeof(scheduler_parameters) = 'object'", name="parameters_object"),
        Index("ix_review_states_profile_due", "profile_id", "due_at"),
    )

    profile_id: Mapped[UUID] = mapped_column(ForeignKey("study_profiles.id"), primary_key=True)
    question_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    fsrs_card: Mapped[JsonObject] = mapped_column(JSONB(none_as_null=True))
    scheduler_version: Mapped[str] = mapped_column(String(64))
    serialization_version: Mapped[int] = mapped_column(Integer)
    scheduler_parameters: Mapped[JsonObject] = mapped_column(JSONB(none_as_null=True))
    due_at: Mapped[datetime] = mapped_column(UTCDateTime())
    last_reviewed_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime())
    version: Mapped[int] = mapped_column(Integer)


class ReviewEventModel(Base):
    __tablename__ = "review_events"
    __table_args__ = (
        UniqueConstraint("profile_id", "request_id", name="uq_review_events_profile_request"),
        CheckConstraint("length(trim(question_id)) > 0", name="question_id_nonblank"),
        CheckConstraint("rating IN ('again', 'hard', 'good', 'easy')", name="rating"),
        CheckConstraint("content_revision > 0", name="content_revision_positive"),
        CheckConstraint(
            "state_before IS NULL OR jsonb_typeof(state_before) = 'object'", name="before_object"
        ),
        CheckConstraint("jsonb_typeof(state_after) = 'object'", name="after_object"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True)
    profile_id: Mapped[UUID] = mapped_column(ForeignKey("study_profiles.id"))
    question_id: Mapped[str] = mapped_column(String(128))
    request_id: Mapped[UUID]
    rating: Mapped[str] = mapped_column(String(8))
    reviewed_at: Mapped[datetime] = mapped_column(UTCDateTime())
    content_revision: Mapped[int] = mapped_column(Integer)
    state_before: Mapped[JsonObject | None] = mapped_column(JSONB(none_as_null=True))
    state_after: Mapped[JsonObject] = mapped_column(JSONB(none_as_null=True))


Index(
    "ix_review_events_profile_reviewed",
    ReviewEventModel.profile_id,
    ReviewEventModel.reviewed_at.desc(),
)


class StudySessionModel(Base):
    __tablename__ = "study_sessions"
    __table_args__ = (
        CheckConstraint("kind = 'review'", name="kind"),
        CheckConstraint("finished_at IS NULL OR finished_at >= started_at", name="time_order"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True)
    profile_id: Mapped[UUID] = mapped_column(ForeignKey("study_profiles.id"))
    kind: Mapped[str] = mapped_column(String(16))
    started_at: Mapped[datetime] = mapped_column(UTCDateTime())
    finished_at: Mapped[datetime | None] = mapped_column(UTCDateTime())


class StudySessionItemModel(Base):
    __tablename__ = "study_session_items"
    __table_args__ = (
        CheckConstraint("position >= 0", name="position_nonnegative"),
        CheckConstraint("length(trim(question_id)) > 0", name="question_id_nonblank"),
        UniqueConstraint(
            "session_id", "question_id", name="uq_study_session_items_session_question"
        ),
    )

    # B-06 explicitly limits foreign keys to profiles. These UUIDs are logical
    # references; session workflows must validate their ownership before writes.
    session_id: Mapped[UUID] = mapped_column(primary_key=True)
    position: Mapped[int] = mapped_column(Integer, primary_key=True)
    question_id: Mapped[str] = mapped_column(String(128))
    review_event_id: Mapped[UUID | None]
