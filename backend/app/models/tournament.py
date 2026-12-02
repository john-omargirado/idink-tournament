from sqlalchemy import Boolean, CheckConstraint, Index, Integer, Text, text
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.models.base import Base


class Tournament(Base):
    __tablename__ = "tournament"
    __table_args__ = (
        CheckConstraint(
            "status IN ('draft', 'registration', 'locked', 'in_progress', "
            "'completed', 'archived')",
            name="ck_tournament_status",
        ),
        Index(
            "uq_tournament_is_active",
            "is_active",
            unique=True,
            sqlite_where=text("is_active = 1"),
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(Text, nullable=False)
    start_date: Mapped[str | None] = mapped_column(Text)
    end_date: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(Text, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    rest_minutes: Mapped[int] = mapped_column(Integer, nullable=False)
    match_minutes: Mapped[int] = mapped_column(Integer, nullable=False)
    changeover_minutes: Mapped[int] = mapped_column(Integer, nullable=False)
    closing_time: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[str] = mapped_column(Text, nullable=False)
    updated_at: Mapped[str] = mapped_column(Text, nullable=False)
