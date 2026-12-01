from sqlalchemy import Text
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.models.base import Base


class AppMeta(Base):
    __tablename__ = "app_meta"

    key: Mapped[str] = mapped_column(Text, primary_key=True)
    value: Mapped[str] = mapped_column(Text, nullable=False)
