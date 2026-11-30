from sqlalchemy import Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.tables.base import Base


class Plan(Base):
    """Тариф подписки на канал."""

    __tablename__ = 'plans'

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    title: Mapped[str] = mapped_column(String, nullable=False)
    cost: Mapped[int] = mapped_column(Integer, nullable=False)
    # Срок подписки в днях, который даёт тариф.
    term: Mapped[int] = mapped_column(Integer, nullable=False)
