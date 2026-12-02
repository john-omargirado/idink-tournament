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


class DivisionRoundRule(Base):
    __tablename__ = "division_round_rule"
    __table_args__ = (
        CheckConstraint(
            "stage IN ('pool', 'knockout', 'third_place')",
            name="ck_division_round_rule_stage",
        ),
        CheckConstraint("best_of IN (1, 3)", name="ck_division_round_rule_best_of"),
        UniqueConstraint("division_id", "stage", "round_number", "is_final"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    division_id: Mapped[int] = mapped_column(
        ForeignKey("division.id", ondelete="CASCADE"), nullable=False
    )
    stage: Mapped[str] = mapped_column(Text, nullable=False)
    round_number: Mapped[int | None] = mapped_column(Integer)
    is_final: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    points_to_win: Mapped[int] = mapped_column(Integer, nullable=False)
    win_by: Mapped[int] = mapped_column(Integer, nullable=False)
    best_of: Mapped[int] = mapped_column(Integer, nullable=False)
