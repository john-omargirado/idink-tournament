from sqlalchemy import Boolean, CheckConstraint, ForeignKey, Integer, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.models.base import Base


class Game(Base):
    __tablename__ = "game"
    __table_args__ = (
        CheckConstraint("game_number BETWEEN 1 AND 3", name="ck_game_number"),
        CheckConstraint("score_a >= 0 AND score_b >= 0", name="ck_game_scores"),
        UniqueConstraint("match_id", "game_number"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    match_id: Mapped[int] = mapped_column(
        ForeignKey("match.id", ondelete="CASCADE"), nullable=False
    )
    game_number: Mapped[int] = mapped_column(Integer, nullable=False)
    score_a: Mapped[int] = mapped_column(Integer, nullable=False)
    score_b: Mapped[int] = mapped_column(Integer, nullable=False)
    is_forfeit: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
