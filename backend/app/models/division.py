from sqlalchemy import (
    Boolean,
    CheckConstraint,
    ForeignKey,
    Integer,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.models.base import Base


class Division(Base):
    __tablename__ = "division"
    __table_args__ = (
        CheckConstraint(
            "gender_group IN ('men', 'women', 'mixed')",
            name="ck_division_gender_group",
        ),
        CheckConstraint(
            "format IN ('round_robin', 'pools_knockout')",
            name="ck_division_format",
        ),
        CheckConstraint(
            "status IN ('setup', 'locked', 'pool_play', 'knockout', 'completed')",
            name="ck_division_status",
        ),
        CheckConstraint("best_of IN (1, 3)", name="ck_division_best_of"),
        UniqueConstraint("tournament_id", "name"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    tournament_id: Mapped[int] = mapped_column(
        ForeignKey("tournament.id", ondelete="CASCADE"), nullable=False
    )
    name: Mapped[str] = mapped_column(Text, nullable=False)
    gender_group: Mapped[str] = mapped_column(Text, nullable=False)
    skill_level: Mapped[str] = mapped_column(
        ForeignKey("skill_level.key", onupdate="CASCADE", ondelete="RESTRICT"),
        nullable=False,
    )
    age_min: Mapped[int | None] = mapped_column(Integer)
    age_max: Mapped[int | None] = mapped_column(Integer)
    format: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(Text, nullable=False, default="setup")
    priority: Mapped[int] = mapped_column(Integer, nullable=False)
    advance_per_pool: Mapped[int] = mapped_column(Integer, nullable=False, default=2)
    third_place_match: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False
    )
    points_to_win: Mapped[int] = mapped_column(Integer, nullable=False, default=11)
    win_by: Mapped[int] = mapped_column(Integer, nullable=False, default=2)
    best_of: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    diff_cap: Mapped[int | None] = mapped_column(Integer)
    forfeit_score_winner: Mapped[int] = mapped_column(
        Integer, nullable=False, default=11
    )
    forfeit_score_loser: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0
    )
    created_at: Mapped[str] = mapped_column(Text, nullable=False)
    updated_at: Mapped[str] = mapped_column(Text, nullable=False)
