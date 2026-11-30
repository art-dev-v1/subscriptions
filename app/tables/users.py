from sqlalchemy import BigInteger, String
from sqlalchemy.orm import Mapped, mapped_column

from app.tables.base import Base


class User(Base):
    """Пользователь бота: справочник имён для админской аналитики.

    Связей с другими таблицами нет намеренно: логика подписок и платежей
    работает по user_id и имена ей не нужны.
    """

    __tablename__ = 'users'

    user_id: Mapped[int] = mapped_column(
        BigInteger, primary_key=True, autoincrement=False
    )
    username: Mapped[str | None] = mapped_column(String, nullable=True)
    full_name: Mapped[str] = mapped_column(String, nullable=False)
