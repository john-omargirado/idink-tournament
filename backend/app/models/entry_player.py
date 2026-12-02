from sqlalchemy import CheckConstraint, ForeignKey, Integer, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.models.base import Base


class EntryPlayer(Base):
    __tablename__ = "entry_player"
    __table_args__ = (
        CheckConstraint("slot IN (1, 2)", name="ck_entry_player_slot"),
        UniqueConstraint("entry_id", "player_id"),
    )

    entry_id: Mapped[int] = mapped_column(
        ForeignKey("entry.id", ondelete="CASCADE"), primary_key=True
    )
    slot: Mapped[int] = mapped_column(Integer, primary_key=True)
    player_id: Mapped[int] = mapped_column(
        ForeignKey("player.id", ondelete="RESTRICT"), nullable=False
    )
