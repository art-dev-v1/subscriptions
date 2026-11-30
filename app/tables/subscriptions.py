from datetime import datetime

from sqlalchemy import BigInteger, Boolean, DateTime
from sqlalchemy.orm import Mapped, mapped_column

from app.tables.base import Base


class Subscription(Base):
    """Подписка пользователя на канал."""

    __tablename__ = 'subscriptions'

    user_id: Mapped[int] = mapped_column(
        BigInteger, primary_key=True, unique=True, autoincrement=False
    )
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    # Напоминание об окончании отправлено. Сбрасывается при продлении, чтобы
    # скрипт не писал одному и тому же человеку каждый запуск.
    notified: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default='0'
    )
