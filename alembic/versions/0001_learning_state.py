"""Learning-state schema and one local profile (B-06).

Revision ID: 0001_learning_state
Revises: None
"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0001_learning_state"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "study_profiles",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("display_name", sa.String(128), nullable=False),
        sa.Column("timezone", sa.String(64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "length(trim(display_name)) > 0", name=op.f("ck_study_profiles_display_name_nonblank")
        ),
        sa.CheckConstraint(
            "length(trim(timezone)) > 0", name=op.f("ck_study_profiles_timezone_nonblank")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_study_profiles")),
    )
    op.create_table(
        "review_states",
        sa.Column("profile_id", sa.Uuid(), nullable=False),
        sa.Column("question_id", sa.String(128), nullable=False),
        sa.Column("fsrs_card", postgresql.JSONB(none_as_null=True), nullable=False),
        sa.Column("scheduler_version", sa.String(64), nullable=False),
        sa.Column("serialization_version", sa.Integer(), nullable=False),
        sa.Column("scheduler_parameters", postgresql.JSONB(none_as_null=True), nullable=False),
        sa.Column("due_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.CheckConstraint(
            "length(trim(question_id)) > 0", name=op.f("ck_review_states_question_id_nonblank")
        ),
        sa.CheckConstraint("version > 0", name=op.f("ck_review_states_version_positive")),
        sa.CheckConstraint(
            "serialization_version > 0",
            name=op.f("ck_review_states_serialization_version_positive"),
        ),
        sa.CheckConstraint(
            "length(trim(scheduler_version)) > 0",
            name=op.f("ck_review_states_scheduler_version_nonblank"),
        ),
        sa.CheckConstraint(
            "jsonb_typeof(fsrs_card) = 'object'", name=op.f("ck_review_states_fsrs_card_object")
        ),
        sa.CheckConstraint(
            "jsonb_typeof(scheduler_parameters) = 'object'",
            name=op.f("ck_review_states_parameters_object"),
        ),
        sa.ForeignKeyConstraint(
            ["profile_id"],
            ["study_profiles.id"],
            name=op.f("fk_review_states_profile_id_study_profiles"),
        ),
        sa.PrimaryKeyConstraint("profile_id", "question_id", name=op.f("pk_review_states")),
    )
    op.create_index("ix_review_states_profile_due", "review_states", ["profile_id", "due_at"])
    op.create_table(
        "review_events",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("profile_id", sa.Uuid(), nullable=False),
        sa.Column("question_id", sa.String(128), nullable=False),
        sa.Column("request_id", sa.Uuid(), nullable=False),
        sa.Column("rating", sa.String(8), nullable=False),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("content_revision", sa.Integer(), nullable=False),
        sa.Column("state_before", postgresql.JSONB(none_as_null=True), nullable=True),
        sa.Column("state_after", postgresql.JSONB(none_as_null=True), nullable=False),
        sa.CheckConstraint(
            "length(trim(question_id)) > 0", name=op.f("ck_review_events_question_id_nonblank")
        ),
        sa.CheckConstraint(
            "rating IN ('again', 'hard', 'good', 'easy')", name=op.f("ck_review_events_rating")
        ),
        sa.CheckConstraint(
            "content_revision > 0", name=op.f("ck_review_events_content_revision_positive")
        ),
        sa.CheckConstraint(
            "state_before IS NULL OR jsonb_typeof(state_before) = 'object'",
            name=op.f("ck_review_events_before_object"),
        ),
        sa.CheckConstraint(
            "jsonb_typeof(state_after) = 'object'", name=op.f("ck_review_events_after_object")
        ),
        sa.ForeignKeyConstraint(
            ["profile_id"],
            ["study_profiles.id"],
            name=op.f("fk_review_events_profile_id_study_profiles"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_review_events")),
        sa.UniqueConstraint("profile_id", "request_id", name="uq_review_events_profile_request"),
    )
    op.create_index(
        "ix_review_events_profile_reviewed",
        "review_events",
        ["profile_id", sa.text("reviewed_at DESC")],
    )
    op.create_table(
        "study_sessions",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("profile_id", sa.Uuid(), nullable=False),
        sa.Column("kind", sa.String(16), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("kind = 'review'", name=op.f("ck_study_sessions_kind")),
        sa.CheckConstraint(
            "finished_at IS NULL OR finished_at >= started_at",
            name=op.f("ck_study_sessions_time_order"),
        ),
        sa.ForeignKeyConstraint(
            ["profile_id"],
            ["study_profiles.id"],
            name=op.f("fk_study_sessions_profile_id_study_profiles"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_study_sessions")),
    )
    op.create_table(
        "study_session_items",
        sa.Column("session_id", sa.Uuid(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("question_id", sa.String(128), nullable=False),
        sa.Column("review_event_id", sa.Uuid(), nullable=True),
        sa.CheckConstraint(
            "position >= 0", name=op.f("ck_study_session_items_position_nonnegative")
        ),
        sa.CheckConstraint(
            "length(trim(question_id)) > 0",
            name=op.f("ck_study_session_items_question_id_nonblank"),
        ),
        sa.PrimaryKeyConstraint("session_id", "position", name=op.f("pk_study_session_items")),
        sa.UniqueConstraint(
            "session_id", "question_id", name="uq_study_session_items_session_question"
        ),
    )
    # Enforce append-only history even for direct SQL/ORM writes. No delete
    # cascade is permitted from profiles. Administrative DDL remains privileged.
    op.execute("""
        CREATE FUNCTION reject_review_event_mutation() RETURNS trigger
        LANGUAGE plpgsql AS $$
        BEGIN
            RAISE EXCEPTION 'review_events are immutable' USING ERRCODE = '23514';
        END;
        $$
    """)
    op.execute("""
        CREATE TRIGGER review_events_immutable
        BEFORE UPDATE OR DELETE OR TRUNCATE ON review_events
        FOR EACH STATEMENT EXECUTE FUNCTION reject_review_event_mutation()
    """)
    # Frozen seed identity. Conflict handling never overwrites profile settings.
    op.execute("""
        INSERT INTO study_profiles (id, display_name, timezone, created_at)
        VALUES ('00000000-0000-0000-0000-000000000001', 'Local profile', 'UTC', CURRENT_TIMESTAMP)
        ON CONFLICT (id) DO NOTHING
    """)


def downgrade() -> None:
    # Destructive by definition: run only on a disposable DB or with explicit
    # operator authorization and a backup. Never invoked during application startup.
    op.drop_table("study_session_items")
    op.drop_table("study_sessions")
    op.drop_table("review_events")
    op.execute("DROP FUNCTION reject_review_event_mutation()")
    op.drop_table("review_states")
    op.drop_table("study_profiles")
