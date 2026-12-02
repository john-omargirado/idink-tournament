from sqlalchemy import (
    Boolean,
    CheckConstraint,
    ForeignKey,
    Index,
    Integer,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.models.base import Base


class Match(Base):
    __tablename__ = "match"
    __table_args__ = (
        CheckConstraint(
            "stage IN ('pool', 'knockout', 'third_place')",
            name="ck_match_stage",
        ),
        CheckConstraint(
            "status IN ('pending', 'ready', 'in_progress', 'completed', 'forfeited')",
            name="ck_match_status",
        ),
        CheckConstraint(
            "source_a_kind IS NULL OR source_a_kind IN ('winner', 'loser')",
            name="ck_match_source_a_kind",
        ),
        CheckConstraint(
            "source_b_kind IS NULL OR source_b_kind IN ('winner', 'loser')",
            name="ck_match_source_b_kind",
        ),
        Index("ix_match_division_stage_round", "division_id", "stage", "round_number"),
        Index("ix_match_status", "status"),
        Index("ix_match_court", "court_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    division_id: Mapped[int] = mapped_column(
        ForeignKey("division.id", ondelete="CASCADE"), nullable=False
    )
    stage: Mapped[str] = mapped_column(Text, nullable=False)
    pool_id: Mapped[int | None] = mapped_column(
        ForeignKey("pool.id", ondelete="SET NULL")
    )
    round_number: Mapped[int] = mapped_column(Integer, nullable=False)
    position: Mapped[int] = mapped_column(Integer, nullable=False)
    entry_a_id: Mapped[int | None] = mapped_column(
        ForeignKey("entry.id", ondelete="SET NULL")
    )
    entry_b_id: Mapped[int | None] = mapped_column(
        ForeignKey("entry.id", ondelete="SET NULL")
    )
    source_a_match_id: Mapped[int | None] = mapped_column(
        ForeignKey("match.id", ondelete="CASCADE")
    )
    source_a_kind: Mapped[str | None] = mapped_column(Text)
    source_b_match_id: Mapped[int | None] = mapped_column(
        ForeignKey("match.id", ondelete="CASCADE")
    )
    source_b_kind: Mapped[str | None] = mapped_column(Text)
    is_bye: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    status: Mapped[str] = mapped_column(Text, nullable=False, default="pending")
    court_id: Mapped[int | None] = mapped_column(
        ForeignKey("court.id", ondelete="SET NULL")
    )
    ready_at: Mapped[str | None] = mapped_column(Text)
    started_at: Mapped[str | None] = mapped_column(Text)
    completed_at: Mapped[str | None] = mapped_column(Text)
    winner_entry_id: Mapped[int | None] = mapped_column(
        ForeignKey("entry.id", ondelete="SET NULL")
    )
    forfeit_by_entry_id: Mapped[int | None] = mapped_column(
        ForeignKey("entry.id", ondelete="SET NULL")
    )
    created_at: Mapped[str] = mapped_column(Text, nullable=False)
    updated_at: Mapped[str] = mapped_column(Text, nullable=False)
