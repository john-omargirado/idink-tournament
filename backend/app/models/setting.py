from sqlalchemy import Text
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.models.base import Base


class Setting(Base):
    __tablename__ = "setting"

    key: Mapped[str] = mapped_column(Text, primary_key=True)
    value: Mapped[str] = mapped_column(Text, nullable=False)
