from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.tables.users import User


class UserRepository:
    """Доступ к таблице пользователей."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def upsert_user(
        self, user_id: int, username: str | None, full_name: str
    ) -> User:
        """Создаёт пользователя или обновляет его имя и username."""
        user = await self.get_user(user_id)
        if user is None:
            user = User(user_id=user_id, username=username, full_name=full_name)
            self._session.add(user)
            await self._session.flush()
            return user

        user.username = username
        user.full_name = full_name
        await self._session.flush()
        return user

    async def get_user(self, user_id: int) -> User | None:
        """Возвращает пользователя по id или None."""
        result = await self._session.execute(
            select(User).where(User.user_id == user_id)
        )
        return result.scalar_one_or_none()
