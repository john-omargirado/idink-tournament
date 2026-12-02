from sqlalchemy import (
    CheckConstraint,
    ForeignKey,
    Index,
    Integer,
    Text,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.models.base import Base


class DrawDraft(Base):
    __tablename__ = "draw_draft"
    __table_args__ = (
        CheckConstraint(
            "status IN ('in_progress', 'complete', 'locked', 'discarded')",
            name="ck_draw_draft_status",
        ),
        CheckConstraint("pool_count >= 2 AND pool_count <= 4", name="ck_draw_pool_count"),
        CheckConstraint("revealed_count >= 0", name="ck_draw_revealed_count"),
        Index(
            "uq_draw_draft_open_division",
            "division_id",
            unique=True,
            sqlite_where=text("status IN ('in_progress', 'complete')"),
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    division_id: Mapped[int] = mapped_column(
        ForeignKey("division.id", ondelete="CASCADE"), nullable=False
    )
    seed: Mapped[str] = mapped_column(Text, nullable=False)
    pool_count: Mapped[int] = mapped_column(Integer, nullable=False)
    pool_sizes_json: Mapped[str] = mapped_column(Text, nullable=False)
    sequence_json: Mapped[str] = mapped_column(Text, nullable=False)
    revealed_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    adjusted_pools_json: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[str] = mapped_column(Text, nullable=False)
    updated_at: Mapped[str] = mapped_column(Text, nullable=False)
